"""GUELAGLOU Video (anciennement Polyglot Video) : lecteur video local avec traduction en direct et sous-titres.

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
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from anti_repetition import collapse_repetitions, loudness, noise_text, suspicious_segment

_SOURCES_36 = [("Détection automatique", "auto"), ("Anglais", "en"), ("Français", "fr"), ("Espagnol", "es"), ("Chinois (mandarin)", "zh"),
           ("Allemand", "de"), ("Italien", "it"), ("Portugais", "pt"), ("Arabe", "ar"), ("Russe", "ru"), ("Néerlandais", "nl"), ("Turc", "tr"), ("Japonais", "ja"), ("Coréen", "ko"), ("Hindi", "hi"), ("Persan", "fa"), ("Polonais", "pl"), ("Ukrainien", "uk"), ("Vietnamien", "vi"), ("Indonésien", "id"), ("Swahili", "sw"), ("Haoussa", "ha"), ("Yoruba", "yo"), ("Lingala", "ln"), ("Amharique", "am"), ("Somali", "so"),
           # reconnues par Meta MMS (reconnaissance_mms.py) : Whisper ne les connait pas
           ("Dioula (expérimental)", "dyu"), ("Baoulé (expérimental)", "bci"), ("Wolof (expérimental)", "wol"), ("Igbo", "ig"),
           ("Bambara", "bm"), ("Akan / Twi", "ak"), ("Éwé", "ee"), ("Mooré", "mos"), ("Peul (Fulfulde)", "ff"), ("Zoulou", "zu"),
           ("Kinyarwanda", "rw")]
MMS_SOURCES = {"dyu", "bci", "wol", "ig", "bm", "ak", "ee", "mos", "ff", "zu", "rw"}   # langues lues par Meta MMS
try:                                               # 26/12/2026 : toutes les langues de reconnaissance_mms.CODES
    import reconnaissance_mms as _mms              # (57 de plus) ; une langue non installee est refusee clairement
    MMS_SOURCES |= set(_mms.CODES)
except Exception:
    pass
_TARGETS_36 = [("Français", "fr"), ("Anglais", "en"), ("Espagnol", "es"), ("Chinois simplifié", "zh"),
           ("Dioula (expérimental)", "dyu"), ("Baoulé (expérimental)", "bci"), ("Wolof (expérimental)", "wol"),
           ("Allemand", "de"), ("Italien", "it"), ("Portugais", "pt"), ("Arabe", "ar"), ("Russe", "ru"), ("Néerlandais", "nl"), ("Turc", "tr"), ("Japonais", "ja"), ("Coréen", "ko"), ("Hindi", "hi"), ("Persan", "fa"), ("Polonais", "pl"), ("Ukrainien", "uk"), ("Vietnamien", "vi"), ("Indonésien", "id"), ("Swahili", "sw"), ("Haoussa", "ha"), ("Yoruba", "yo"), ("Igbo", "ig"), ("Bambara", "bm"), ("Akan / Twi", "ak"), ("Éwé", "ee"), ("Mooré", "mos"), ("Peul (Fulfulde)", "ff"), ("Lingala", "ln"), ("Amharique", "am"), ("Somali", "so"), ("Zoulou", "zu"), ("Kinyarwanda", "rw")]
_AFRICAN_36 = {"dyu", "bci", "wol"} | {'de', 'it', 'pt', 'ar', 'ru', 'nl', 'tr', 'ja', 'ko', 'hi', 'fa', 'pl', 'uk', 'vi', 'id', 'sw', 'ha', 'yo', 'ig', 'bm', 'ak', 'ee', 'mos', 'ff', 'ln', 'am', 'so', 'zu', 'rw'}  # langues traduites par NLLB-200
QUALITIES = [("Normale (recommandée)", "base", 1), ("Rapide, moins précise", "tiny", 1), ("Précise, plus lente", "base", 5)]
# Les modeles plus gros (small, large-v3-turbo) ont ete essayes le 15/12/2026 : moins bons dans ce lecteur
# (langue mal reconnue, ponctuation perdue). Ils restent reserves a Polyglot Direct.
DISPLAY = ["Traduction", "Traduction + original", "Original", "Sous-titres masqués"]
AUTO_CODES = {"en", "fr", "es", "zh"} | {'am', 'ar', 'de', 'fa', 'ha', 'hi', 'id', 'it', 'ja', 'ko', 'ln', 'nl', 'pl', 'pt', 'ru', 'so', 'sw', 'tr', 'uk', 'vi', 'yo'}
LANG_NAMES = {"en": "anglais", "fr": "français", "es": "espagnol", "zh": "chinois",
              "dyu": "dioula", "bci": "baoulé", "wol": "wolof",
              "de": "allemand", "it": "italien", "pt": "portugais", "ar": "arabe", "ru": "russe", "nl": "néerlandais", "tr": "turc", "ja": "japonais", "ko": "coréen", "hi": "hindi", "fa": "persan", "pl": "polonais", "uk": "ukrainien", "vi": "vietnamien", "id": "indonésien", "sw": "swahili", "ha": "haoussa", "yo": "yoruba", "ig": "igbo", "bm": "bambara", "ak": "akan", "ee": "éwé", "mos": "mooré", "ff": "peul", "ln": "lingala", "am": "amharique", "so": "somali", "zu": "zoulou", "rw": "kinyarwanda"}
# ---- 18/12/2026 : les 202 langues de NLLB-200 (table unique moteur-local/langues_nllb.py) ----------------
# Les 36 langues d'origine gardent leur nom et leur place en tete de liste (glou_video_prefs.json et
# « Mes travaux » retrouvent la langue par son nom) ; les autres suivent, par ordre alphabetique.
# Les listes deroulantes (glou_ui.Dropdown) ont une recherche par nom et affichent a droite ce qui marche
# pour chaque langue sur ce PC : « texte · écoute Whisper · voix Piper » (langues_nllb.resume_capacites).
import langues_nllb                                  # noqa: E402  (moteur-local est deja dans sys.path)


def _sans_accents(texte):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


_DEJA = {code for _nom, code in _TARGETS_36}
_AUTRES = sorted(((nom, code) for code, _jeton, nom, _w in langues_nllb.LANGUES if code not in _DEJA),
                 key=lambda item: _sans_accents(item[0]))
TARGETS = _TARGETS_36 + _AUTRES
SOURCES = _SOURCES_36 + _AUTRES                      # sans ecoute : utilisable avec les sous-titres d'un site
AFRICAN = _AFRICAN_36 | {code for _nom, code in _AUTRES}          # langues traduites par NLLB-200
AUDIO_CODES = AUTO_CODES | langues_nllb.WHISPER      # ecoutees par Whisper quand on les choisit
for _code, _jeton, _nom, _w in langues_nllb.LANGUES:
    LANG_NAMES.setdefault(_code, _nom[0].lower() + _nom[1:])     # « créole haïtien », « arabe marocain (darija) »


def language_choices(table):
    """Options d'une liste deroulante de langues : (nom, nom, icone, indication de ce qui marche)."""
    options = []
    for name, code in table:
        hint = "" if code == "auto" else langues_nllb.resume_capacites(code)
        options.append((name, name, None, hint))
    return options


MEDIA_TYPES = [("Vidéos et audios", "*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.wmv *.flv *.mpg *.mpeg *.ts *.3gp *.mp3 *.wav *.m4a *.ogg *.aac *.flac *.wma"),
               ("Tous les fichiers", "*.*")]
import glou_theme as theme                         # palettes et mode sombre / clair (glou_theme.py)
import glou_ui as ui                               # composants modernes (boutons, cartes, menus, messages...)
import glou_video_ui as vui                        # frise, transcription en cartes, ecran video
APP_TITLE = f"{theme.APP_NAME} Vidéo"
CLOSE_TIMEOUT = 5                                  # secondes : au-dela, la fermeture est forcee (App.close)
REFRESH_STATE = ROOT / "glou_reprise.json"            # position a reprendre apres « Actualiser »
VIDEO_PREFS = ROOT / "glou_video_prefs.json"       # langues, volume, disposition... (cree au premier reglage)
DEFAULT_SPLIT = 0.6                                # lecteur 60 % / transcription 40 %
SPEEDS = [(0.5, "0,5×"), (0.75, "0,75×"), (1.0, "1×"), (1.25, "1,25×"), (1.5, "1,5×"), (2.0, "2×")]
FRAME_RATIOS = [(9 / 16, "9:16 · TikTok, Reels, Shorts"), (1.0, "1:1 · carré"), (4 / 5, "4:5 · portrait Instagram"),
                (16 / 9, "16:9 · YouTube, ordinateur"), (21 / 9, "21:9 · panoramique")]
SUB_COLOR, SUB_ORIGINAL = "#F5F6F8", "#AEB4BF"     # sous-titres sous l'image (ecran toujours sombre)


def load_video_prefs():
    try:
        data = json.loads(VIDEO_PREFS.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_video_prefs(prefs):
    try:
        tmp = VIDEO_PREFS.with_suffix(".tmp")
        tmp.write_text(json.dumps(prefs, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, VIDEO_PREFS)
    except OSError:
        pass


def friendly_error(text):
    """Message comprehensible a partir d'une erreur technique."""
    low = text.lower()
    if "memory" in low or "mémoire" in low:
        return "L'ordinateur manque de mémoire. Fermez d'autres programmes ou choisissez une qualité plus rapide."
    if "network" in low or "connexion" in low or "http" in low or "timeout" in low:
        return "Le service en ligne ne répond pas. Vérifiez la connexion Internet ou repassez en mode 100 % local."
    if "model" in low or "modèle" in low:
        return "Un modèle d'IA nécessaire est indisponible. Relancez l'installation des modèles."
    return text if len(text) < 160 else "Une erreur est survenue pendant la traduction. Les détails techniques sont ci-dessous."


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

def is_link(path):
    """Vrai pour une video « lue en ligne » (fichier .lien, voir source_lien.py)."""
    return str(path).lower().endswith(".lien")


def open_media(path, kind="video", track=0):
    """Ouvre une video locale ou le flux Internet d'un .lien (meme objet PyAV dans les deux cas)."""
    if is_link(path):
        import source_lien
        return source_lien.open_media(path, kind, track)
    import av
    return av.open(str(path))


def probe(path):
    """Duree, taille de l'image (ou None) et presence du son."""
    import av
    if is_link(path):
        import source_lien
        return source_lien.probe(path)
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


def audio_tracks(path):
    """Noms des pistes audio du fichier : ['Piste 1 · français · stéréo', ...]."""
    import av
    if is_link(path):
        import source_lien
        return source_lien.audio_tracks(path)
    names = []
    with av.open(str(path)) as container:
        for i, stream in enumerate(container.streams.audio):
            parts = [f"Piste {i + 1}"]
            language = (stream.metadata or {}).get("language")
            if language and language != "und":
                parts.append(language)
            channels = getattr(stream.codec_context, "channels", 0) or 0
            if channels:
                parts.append("mono" if channels == 1 else "stéréo" if channels == 2 else f"{channels} canaux")
            names.append(" · ".join(parts))
    return names


def read_audio(container, stream, start, end, rate, layout, fmt):
    """Decode le son entre start et end (secondes), reechantillonne, renvoie un tableau numpy entrelace."""
    import av
    import numpy as np
    channels = 2 if layout == "stereo" else 1
    try:
        import source_lien
        linked = source_lien.linked(container)
    except ImportError:
        linked = None
    if not linked:
        return _read_audio(container, stream, start, end, rate, layout, fmt, channels)
    # Video en ligne : le fichier temporaire grandit encore. Le temps deja recu n'est qu'estime (taille du fichier) ;
    # on verifie donc que le passage lu est COMPLET, sinon on attend la suite et on relit (avant : fin de phrase
    # coupee, phrases cassees en deux, erreur « End of file »).
    import av
    wanted = (end - start) * rate * channels
    margin = 0.5
    data = np.zeros(0, dtype=np.float32 if fmt == "flt" else np.int16)
    for attempt in range(40):
        own = None
        try:
            own = source_lien.fresh(container, end + margin)
            data = _read_audio(own, own.streams.audio[0], start, end, rate, layout, fmt, channels)
            if len(data) >= wanted - rate * channels * 0.1 or source_lien.feed_done(container):
                return data
        except (av.error.EOFError, av.error.InvalidDataError):
            if source_lien.feed_done(container) and attempt > 1:
                raise
        finally:
            if own is not None:
                own.close()
        margin += 8.0                                   # attendre davantage de donnees avant de relire
        time.sleep(0.5)
    return data


def _read_audio(container, stream, start, end, rate, layout, fmt, channels):
    import av
    import numpy as np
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


# Mode chant : titre qui annonce une chanson (le mode « auto » s'active alors tout seul).
import re as _re
SONG_WORDS = _re.compile(r"(worship|song|lyrics?|music video|official (music )?video|hymn|gospel|praise|choir|cover|"
                         r"remix|feat\.|ft\.|spontaneous|acoustic|live session|chant|chanson|louange|cantique|adoration|"
                         r"clip officiel|parole|refrain|chorale|musique)", _re.I)


# Version du mode chant : une traduction de chanson faite avec une version plus ancienne (17/12 : vers sautes entre deux
# fenetres, lignes recollees abimees) est signalee a l'ouverture, avec la proposition de la refaire.
SONG_VERSION = 2
SONG_VAD = {"threshold": 0.2, "min_silence_duration_ms": 1500, "speech_pad_ms": 600}


def song_suspicious(segment):
    """Filtre anti-texte-invente adapte au chant (refrains repetes, voix couverte par la musique)."""
    ratio = getattr(segment, "compression_ratio", 1.0) or 1.0
    no_speech = getattr(segment, "no_speech_prob", 0.0) or 0.0
    logprob = getattr(segment, "avg_logprob", 0.0) or 0.0
    return ratio > 3.2 or (no_speech > 0.7 and logprob < -1.0) or logprob < -1.6 or noise_text(segment.text)


def join_fragments(lines, gap=2.5, longest=12.0):
    """Chant : un bout de vers isole (« Is the Lord », « lifted. ») se traduit mal tout seul ; il est rattache
    au vers voisin."""
    out = []
    for start, end, text in lines:
        # bout de vers detache par une longue pause (« I » ... « saw the Lord ») : rattache a la suite, qui
        # commence par une minuscule ; il s'affiche avec elle.
        if (out and len(out[-1][2].split()) <= 2 and not out[-1][2].rstrip().endswith((".", "!", "?"))
                and text[:1].islower() and start - out[-1][1] <= 20):
            text = out.pop()[2].rstrip() + " " + text
        short = len(text.split()) <= 3
        if out and short and start - out[-1][1] <= gap and end - out[-1][0] <= longest:
            a, _b, previous = out[-1]
            out[-1] = (a, end, (previous.rstrip() + " " + text.lstrip()).strip())
            continue
        if out and len(out[-1][2].split()) <= 3 and start - out[-1][1] <= gap and end - out[-1][0] <= longest:
            a, _b, previous = out[-1]
            out[-1] = (a, end, (previous.rstrip() + " " + text.lstrip()).strip())
            continue
        out.append((start, end, text))
    return out


# Mots de louange souvent chantes seuls ou repetes : le traducteur local les rate hors d'une phrase
# (« Holy. » donnait « Je vous en prie. »).
SONG_WORDS_FR = {"holy": "saint", "glory": "gloire", "hallelujah": "alléluia", "halleluyah": "alléluia",
                 "alleluia": "alléluia", "amen": "amen", "hosanna": "hosanna", "worthy": "digne", "jesus": "Jésus",
                 "lord": "Seigneur", "yes": "oui", "oh": "oh", "praise": "louange", "worship": "adoration",
                 "grace": "grâce", "mercy": "miséricorde", "love": "amour", "sing": "chantez", "come": "viens"}


def translation_cloud_ready():
    try:
        import cloud_ai
        return cloud_ai.translation_enabled()
    except Exception:
        return False


class Lyrics:
    """Paroles deja entendues dans le chant. Un vers revient souvent (refrain) : quand un mot y differe une seule
    fois alors que les autres fois disent autre chose (« love » 1 fois / « Lord » 3 fois dans « I saw the _ »),
    la version la plus entendue l'emporte."""

    def __init__(self):
        self.lines = []                       # (debut, texte)

    @staticmethod
    def words(text):
        return [w.lower() for w in _re.findall(r"[^\W_]+(?:'[^\W_]+)?", text)]

    def counts(self, before, after):
        """Mots entendus entre ces voisins (2 mots avant, 2 mots apres), dans toutes les lignes."""
        seen = {}
        for _when, text in self.lines:
            tokens = self.words(text)
            for i in range(2, len(tokens) - 2):
                if tuple(tokens[i - 2:i]) == before and tuple(tokens[i + 1:i + 3]) == after:
                    seen[tokens[i]] = seen.get(tokens[i], 0) + 1
        return seen

    def better(self, text):
        """(mot faux, bon mot, mot d'avant) pour cette ligne d'apres les autres lignes, sinon None.
        Le contexte est large (2 mots de chaque cote) pour ne corriger que des vers vraiment repetes."""
        tokens = self.words(text)
        for i in range(2, len(tokens) - 2):
            seen = self.counts(tuple(tokens[i - 2:i]), tuple(tokens[i + 1:i + 3]))
            mine = seen.get(tokens[i], 0)
            best = max(seen.items(), key=lambda kv: kv[1], default=(None, 0))
            # la version majoritaire doit etre entendue au moins 2 fois et plus souvent que celle-ci
            if best[0] and best[0] != tokens[i] and best[1] >= 2 and best[1] > mine and len(best[0]) > 1:
                return tokens[i], best[0], tokens[i - 1]
        return None

    def cased(self, word):
        """Le mot comme il est ecrit le plus souvent dans les paroles (« Lord » et non « lord »)."""
        forms = {}
        for _when, text in self.lines:
            for found in _re.findall(r"(?i)\b" + _re.escape(word) + r"\b", text):
                forms[found] = forms.get(found, 0) + 1
        return max(forms.items(), key=lambda kv: (kv[1], kv[0][:1].isupper()))[0] if forms else word

    def replace(self, text, wrong, right, before):
        right = self.cased(right)

        def swap(match):
            word = match.group(2)
            fixed = right[:1].upper() + right[1:] if word[:1].isupper() else right
            return match.group(1) + fixed
        return _re.sub(r"(?i)(\b" + _re.escape(before) + r"\W+)(" + _re.escape(wrong) + r")\b", swap, text, count=1)

    def correct(self, text):
        found = self.better(text)
        return self.replace(text, *found) if found else text

    def add(self, start, text):
        """Ajoute une ligne ; renvoie les corrections a faire dans les lignes deja affichees."""
        self.lines.append((start, text))
        fixes = []
        for index, (when, old) in enumerate(self.lines[:-1]):
            found = self.better(old)
            if found:
                new = self.replace(old, *found)
                if new != old:
                    self.lines[index] = (when, new)
                    fixes.append((when, old, new))
        return fixes


def song_piece(engine, text, language, target):
    """Traduit un morceau de vers ; un mot simplement repete (« Holy, holy, holy ») est traduit une fois."""
    words = _re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text)
    if words and len({w.lower() for w in words}) == 1:
        word = words[0].lower()
        one = SONG_WORDS_FR.get(word) if (language, target) == ("en", "fr") else None
        if one is None:
            if len(words) == 1:
                return (engine.translate_text(text, language, target, final=True) or text).strip()
            one = (engine.translate_text(word, language, target, final=True) or words[0]).strip(" .,!?;:")
            one = one.split()[0] if one.split() else words[0]
        first = one[:1].upper() + one[1:]
        end = text.rstrip()[-1:] if text.rstrip()[-1:] in ".!?," else ""
        return ", ".join([first] + [one.lower()] * (len(words) - 1)) + end
    result = (engine.translate_text(text, language, target, final=True) or text).strip()
    if target == "fr" and "?" not in text and result.startswith(("Est-ce que ", "Est-ce qu'")):
        # chant : « Is the Lord of hosts » (le debut du vers est tombe) n'est pas une question
        if result.startswith("Est-ce que "):
            result = "C'est " + result[len("Est-ce que "):]
        else:                                   # « Est-ce qu'il est saint » -> « Il est saint »
            rest = result[len("Est-ce qu'"):]
            result = rest[:1].upper() + rest[1:]
        result = result.rstrip(" ?")
    return result


# ---- Paroles connues d'un chant (traduction de reference collee par l'utilisateur)
_LYRIC_STOP = {"le", "la", "les", "l", "de", "du", "des", "d", "un", "une", "et", "est", "c", "ce", "il", "elle", "on",
               "nous", "vous", "tu", "je", "j", "a", "au", "aux", "en", "sur", "sa", "son", "ses", "que", "qu", "oh",
               "the", "is", "a", "of", "and", "he", "we", "you", "it", "s"}


def _lyric_keys(text):
    import unicodedata
    plain = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return {w[:5] for w in _re.findall(r"[a-z]+", plain) if w not in _LYRIC_STOP}


def lyric_clauses(text):
    """Lignes de reference decoupees en propositions (virgule, point) : chaque morceau peut remplacer une ligne."""
    clauses, previous = [], ""
    for line in text.splitlines():
        line = line.strip(" \t-–•")
        if not line:
            continue
        # un vers sur deux lignes (« Nous chantons saint, saint, saint » / « Est le seigneur des armées ») :
        # les deux lignes ensemble sont aussi une reference (avant, « Nous chantons » disparaissait)
        if previous and previous[-1:] not in ".!?" and _re.match(
                r"(?i)(est|et|qui|que|dont|de|du|des|à|au|aux|pour|car|mais|is|are|and|who|that|of|to)\b", line):
            clauses.append(previous.rstrip(",;") + " " + line[:1].lower() + line[1:])
        previous = line
        clauses.append(line)
        parts = [p.strip() for p in _re.split(r"(?<=[,.;!?])\s+", line) if p.strip()]
        if len(parts) > 1:
            clauses.extend(p for p in parts if len(p.split()) >= 3)   # pas de morceau d'un ou deux mots
    unique = []
    for c in clauses:
        if c not in unique:
            unique.append(c)
    return unique


def best_lyric(sentence, clauses):
    """Proposition de reference qui dit la meme chose que cette phrase traduite, sinon None."""
    mine = _lyric_keys(sentence)
    if not mine:
        return None
    best, best_score = None, (0, 0.0, 0.0, -9.0)
    for clause in clauses:
        theirs = _lyric_keys(clause)
        if not theirs:
            continue
        common = len(mine & theirs)
        if common < 2 and mine != theirs:
            continue
        # la reference doit etre couverte a moitie, et la phrase traduite a 40 % (mots mal entendus tolérés)
        if common / len(theirs) < 0.5 or common / len(mine) < 0.4:
            continue
        length = len(clause.split()) / max(1, len(sentence.split()))
        if not 0.5 <= length <= 2.0:
            continue
        # a egalite : la reference qui n'ajoute pas d'idee absente de la phrase, puis la longueur la plus proche
        score = (common, round(min(common / len(mine), common / len(theirs)), 2), -len(theirs - mine),
                 -abs(length - 1))
        if score > best_score:
            best, best_score = clause, score
    return best


def apply_lyrics(translation, clauses):
    """Remplace chaque phrase de la traduction par la ligne de reference correspondante quand il y en a une."""
    # deux vers colles sans ponctuation (« … de tous Nous chantons … ») : coupes avant le debut du second
    pieces = [p for p in _re.split(r"(?<=[.!?])\s+|\s+(?=(?:Nous|Vous|Tu|Il|Elle|On|Je|J'|C'est|Oui|Dites|Chantez)\b)",
                                  translation) if p and p.strip()]
    if len(pieces) <= 1:
        whole = best_lyric(translation, clauses)
        return _fix_lyric_case(whole, translation) if whole else translation
    out, n = [], 0
    while n < len(pieces):
        piece = pieces[n]
        found = best_lyric(piece, clauses)
        follows = n + 1 < len(pieces) and pieces[n + 1].lstrip()[:1].islower()   # suite du meme vers
        if n + 1 < len(pieces) and ((follows and found) or (not found and not best_lyric(pieces[n + 1], clauses))):
            # un vers coupe par un point (« … sur un trône. Haute et élevée. ») : les deux morceaux, chacun sans
            # reference, sont compares ensemble ; gardes seulement si chacun apporte un mot du vers
            both = piece.rstrip() + " " + pieces[n + 1].lstrip()
            joined = best_lyric(both, clauses)
            # suite du meme vers : gardee seulement si l'ensemble donne le meme vers que le debut seul
            if joined and (not found or joined == found) and all(
                    _lyric_keys(part) & _lyric_keys(joined) for part in (piece, pieces[n + 1])):
                out.append(_fix_lyric_case(joined, both))
                n += 2
                continue
        out.append(_fix_lyric_case(found, piece) if found else piece)
        n += 1
    return " ".join(out)


def _fix_lyric_case(text, sentence=""):
    text = text.strip().rstrip(",;")
    if sentence.rstrip()[-1:] in ".!?" and text[-1:] not in ".!?":
        text += sentence.rstrip()[-1:]
    if text.lower().startswith("est "):
        # « Est le seigneur des armées » (suite d'un vers) : on garde le sujet de la phrase (« C'est », « Il est »)
        at = sentence.lower().find("est ")
        if at > 0:
            text = sentence[:at] + text[:1].lower() + text[1:]
    return text[:1].upper() + text[1:]


def lyrics_path(video):
    return Path(f"{video}.paroles.txt")


def media_title(video):
    """Titre de la video (page du site pour un lien, sinon nom du fichier)."""
    try:
        if is_link(video):
            import source_lien
            return str(source_lien.load(video).get("titre") or Path(video).stem)
    except Exception:
        pass
    return Path(str(video)).stem.replace("_", " ")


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

    def __init__(self, path, duration, has_audio, tmpdir, track=0, speed=1.0):
        self.path, self.duration, self.tmp = path, duration, Path(tmpdir)
        if is_link(path):
            self.CHUNK = 20.0                         # en ligne : morceaux plus courts, le son demarre plus vite
        self.track, self.speed = track, speed           # piste audio choisie ; vitesse de lecture (1 = normale)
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
            # en ligne : une piste son par langue = un flux a part (le conteneur n'a qu'une piste)
            container = open_media(self.path, "audio", self.track)
            stream = container.streams.audio[0 if is_link(self.path) else min(self.track, len(container.streams.audio) - 1)]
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
                out = self.tmp / f"son{self.track}_{index}.wav"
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
            if self.speed != 1.0:
                try:
                    mci(f"set {alias} speed {int(self.speed * 1000)}")
                except RuntimeError as error:
                    log(f"Vitesse non prise en charge : {error}")
            mci(f"play {alias} from {int(offset * 1000)}")
        except RuntimeError as error:
            log(f"Son indisponible : {error}")
            self.error = str(error)
            self.has_audio = False
            self.base_pos, self.clock_start = index * self.CHUNK + offset, time.monotonic()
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
            self.base_pos, self.clock_start = at, time.monotonic()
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

    def set_speed(self, speed):
        """Change la vitesse de lecture (le son repart a la meme position)."""
        position = self.position()
        self.speed = speed
        if self.playing:
            self.play(position)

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
            return min(self.duration, getattr(self, "base_pos", 0.0) + (time.monotonic() - self.clock_start) * self.speed)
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
            container = open_media(self.path, "video")
            stream = container.streams.video[0]
            stream.thread_type = "AUTO"
        except Exception:
            log("Image : " + traceback.format_exc())
            return
        online = is_link(self.path)
        while not self.stopped:
            generation, target = self.generation, self.request
            self.wake.clear()
            try:
                if online:
                    # video en ligne : attendre que ce moment soit arrive, rouvrir le fichier temporaire
                    import source_lien
                    container = source_lien.reopen(container, target + 2.0,
                                                   stop=lambda: self.stopped or generation != self.generation)
                    stream = container.streams.video[0]
                    stream.thread_type = "AUTO"
                container.seek(int(max(0.0, target) * 1_000_000), backward=True)
                last = None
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
                    last = when
                else:
                    if online and last is not None and not source_lien.feed_done(container) and generation == self.generation:
                        self.request = last + 0.001       # la suite n'est pas encore arrivee : on reprend juste apres
                        continue
                    while not self.stopped and generation == self.generation:
                        self.wake.wait(0.25)
            except InterruptedError:
                continue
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
    sinon voix de Windows. La vitesse s'adapte pour rester calee sur la video.
    Phase 1 (18/12/2026) : voix d'homme ou de femme selon le reglage commun (moteur-local/voix_genre.py)."""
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
                                     ".GetInstalledVoices()|%{$_.VoiceInfo.Culture.Name+'|'+$_.VoiceInfo.Name+'|'+"
                                     "$_.VoiceInfo.Gender}"],
                                    capture_output=True, text=True, timeout=30, creationflags=0x08000000)
            for line in result.stdout.splitlines():
                culture, name, gender = (line.strip().split("|") + ["", ""])[:3]
                if name:
                    # langue -> {genre: voix} ; la premiere voix de chaque genre est gardee
                    genre = {"Male": "homme", "Female": "femme"}.get(gender.strip(), "femme")
                    self.windows_voices.setdefault(culture.split("-")[0].lower(), {}).setdefault(genre, name)
        except Exception:
            log("Voix Windows : " + traceback.format_exc())

    def windows_voice(self, language, genre=None):
        """Voix Windows du genre choisi pour la langue (sinon l'autre genre), ou None.
        genre (Phase 3) : genre de la personne qui parle ; None = reglage commun."""
        import voix_genre
        voices = self.windows_voices.get(language) or {}
        wanted = genre or voix_genre.genre()
        return voices.get(wanted) or next(iter(voices.values()), None)

    # Voix Piper a utiliser pour une langue, dans le genre choisi : (modele, locuteur, genre) ou None.
    def piper_choice(self, language, genre=None):
        import voix_genre
        return voix_genre.piper_voice(language, genre)

    def piper_file(self, language):
        return self.piper_choice(language) is not None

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
        import voix_genre
        if self.has_piper(language):
            if not self.piper_file(language):
                return "voix naturelle africaine (Meta MMS)"
            obtained = self.piper_choice(language)[2]
            return "voix naturelle (Piper), " + voix_genre.GENRES[voix_genre.genre()].lower() + voix_genre.note(obtained)
        name = self.windows_voice(language)
        return f"voix Windows « {name.replace('Microsoft ', '').replace(' Desktop', '')} »" if name else None

    # -- Piper : fichiers WAV prepares a l'avance dans un fil separe
    def _worker(self):
        while True:
            key, text, language, budget, genre = self.jobs.get()
            if key in self.files or language in self.piper_failed:
                self.pending.discard(key)
                continue
            try:
                path = self.tmp / f"voix{abs(hash(key))}.wav"
                estimate = max(0.5, len(text) / 14.0)
                scale = max(0.62, min(1.0, budget / estimate)) if budget else 1.0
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
                model, speaker, _genre = self.piper_choice(language, genre)   # genre choisi / de la personne
                voice = self.piper.get(str(model))
                if voice is None:
                    voice = self.piper[str(model)] = PiperVoice.load(str(model), use_cuda=False)
                with wave.open(str(path), "wb") as output:
                    try:
                        from piper import SynthesisConfig
                        voice.synthesize_wav(text, output, syn_config=SynthesisConfig(length_scale=scale,
                                                                                      speaker_id=speaker))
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
    def prepare(self, key, text, language, budget, genre=None):
        if self.has_piper(language) and key not in self.files and key not in self.pending:
            self.pending.add(key)
            self.jobs.put((key, text, language, budget, genre))

    def ready(self, key, language):
        """La phrase peut-elle etre dite tout de suite ?"""
        return not self.has_piper(language) or key in self.files

    # -- lecture
    def speak(self, key, text, language, budget, genre=None):
        if self.has_piper(language):
            self.prepare(key, text, language, budget, genre)
            self.wanted = key
            self.tick()
            return True
        voice = self.windows_voice(language, genre)
        if not voice:
            return False
        if self.sapi is None or self.sapi.poll() is not None:
            self.sapi = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                          "-Command", SAPI_SCRIPT], stdin=subprocess.PIPE, text=True,
                                         encoding="ascii", creationflags=0x08000000)
        # Vitesse : la voix Windows lit environ 14 caracteres par seconde a la vitesse 0.
        import math
        now = time.monotonic()
        remaining = max(0.0, getattr(self, "sapi_end", 0.0) - now)
        # La phrase en cours se termine bientot : la nouvelle attend son tour (un peu plus vite pour rattraper) ;
        # sinon on coupe (sinon la voix prendrait trop de retard sur la video).
        queue_it = 0 < remaining <= 1.5
        available = max(0.8, (budget or 3.0) - (remaining if queue_it else 0.0))
        needed = (len(text) / 14.0) / available
        rate = 0 if needed <= 1 else min(7, round(10 * math.log(needed) / math.log(3)))
        speed = 3 ** (rate / 10)
        self.sapi_end = (now + remaining if queue_it else now) + len(text) / 14.0 / speed
        self._send({"cmd": "say", "text": text, "voice": voice, "rate": rate, "volume": self.volume, "cancel": not queue_it})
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
        if self.alias:
            # La phrase precedente se termine dans moins de 1,5 s : on la laisse finir (avant, elle etait coupee).
            try:
                mode = mci(f"status {self.alias} mode")
                remaining = (int(mci(f"status {self.alias} length") or 0) - int(mci(f"status {self.alias} position") or 0)) / 1000
                if mode == "playing" and 0 < remaining <= 1.5:
                    return
            except (RuntimeError, ValueError):
                pass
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

    def genre_changed(self):
        """Le genre de voix a change : les phrases deja preparees avec l'ancienne voix sont oubliees."""
        with self.lock:
            self.files.clear()
        self.piper_failed.clear()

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
    SONG_LEAD = 4.0          # chant : secondes relues avant la fenetre (le vers en cours aide Whisper)

    def __init__(self, path, duration, source, target, quality, events, covered=None, language=None, song=False,
                 title=""):
        super().__init__(daemon=True)
        self.song, self.title = song, title
        self.lyrics = Lyrics()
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

    def read_window(self, container, stream, start, end):
        """Son de la fenetre a ecouter (16 kHz mono pour Whisper). Mode chant avec la separation installee
        (Phase 2) : la voix est d'abord isolee de la musique par Demucs, les paroles sortent plus nettes.
        Au moindre souci, retour au son d'origine pour toute la suite."""
        if getattr(self, "isolate", False):
            try:
                import separation_voix
                stereo = read_audio(container, stream, start, end, 44100, "stereo", "flt")
                return separation_voix.voice_16k(stereo)
            except Exception:
                log("Mode chant (voix isolee) : " + traceback.format_exc())
                self.isolate = False
                self.emit("status", "Mode chant : séparation de la voix impossible, son d'origine utilisé.")
        return read_audio(container, stream, start, end, 16000, "mono", "flt")

    def fix_earlier_lyrics(self, engine, start, text):
        """Un vers entendu plusieurs fois corrige les fois ou il a ete mal entendu (« I saw the love » au tout
        debut, alors que le refrain dit ensuite trois fois « I saw the Lord ») : la ligne deja affichee est corrigee."""
        for when, old, new in self.lyrics.add(start, text):
            try:
                if getattr(self, "cloud_only", False) or translation_cloud_ready():
                    import cloud_ai
                    translation = cloud_ai.translate(new, self.language, self.target, history=self.recent)
                else:
                    parts = [part for part in _re.split(r"(?<=[.!?])\s+", new) if part.strip()]
                    translation = " ".join(song_piece(engine, part, self.language, self.target) for part in parts)
                self.emit("fix", {"start": when, "original": new, "translation": translation, "avant": old})
            except Exception:
                log("Mode chant (correction d'un vers) : " + traceback.format_exc())

    def song_second_chance(self, model, audio, language, length, found):
        """Chant : un passage bien audible qui donne tres peu de texte (essai du 17/12 : 30 s de refrain
        perdues d'un essai a l'autre) est relu avec d'autres reglages ; la lecture la plus fournie est gardee."""
        said = sum(len(text.split()) for _a, _b, text in found)
        if said >= length / 3 or loudness(audio) <= 0.02:
            return found
        best, best_words = found, said
        for options in ({"vad_filter": True, "vad_parameters": SONG_VAD, "initial_prompt": (self.title[:150] + ".") or None},
                        {"vad_filter": False, "initial_prompt": "Song lyrics."}):
            try:
                segments, _info = model.transcribe(audio, language=language, beam_size=self.beam, word_timestamps=True,
                                                   condition_on_previous_text=False, **options)
                lines = []
                for seg in segments:
                    if song_suspicious(seg) or _re.sub(r"[^a-z ]", "", seg.text.lower()).strip() in ("song lyrics", ""):
                        continue
                    for a, b, piece in split_segment(seg):
                        text, _ = collapse_repetitions(piece)
                        if text:
                            lines.append((a, b, text))
                words = sum(len(text.split()) for _a, _b, text in lines)
                if words > best_words * 1.5 + 2:
                    best, best_words = lines, words
            except Exception:
                log("Mode chant (seconde lecture) : " + traceback.format_exc())
            if best_words >= length / 3:
                break
        return sorted(best)

    def without_prompt_echo(self, model, audio, language, prompt, segments):
        """Mode chant : sur un passage peu clair, Whisper recopie parfois la consigne (« Song lyrics. ») a la place
        du vers chante. Ces lignes sont retirees et le passage est relu sans consigne pour retrouver le vrai vers."""
        import re as re_

        def words(text):
            return set(re_.findall(r"[a-z0-9']+", text.lower()))
        given = words(prompt)
        echoes = [seg for seg in segments if words(seg.text) and words(seg.text) <= given]
        if not echoes:
            return segments
        kept = [seg for seg in segments if seg not in echoes]
        try:
            again, _info = model.transcribe(audio, language=language, beam_size=self.beam, vad_filter=True,
                                            condition_on_previous_text=False, word_timestamps=True,
                                            vad_parameters=SONG_VAD,
                                            initial_prompt=(self.title[:150] + ".") if self.title else None)
            for seg in again:
                if words(seg.text) <= given:
                    continue
                if any(seg.start < echo.end and seg.end > echo.start for echo in echoes) and \
                        not any(seg.start < k.end - 0.3 and seg.end > k.start + 0.3 for k in kept):
                    kept.append(seg)
        except Exception:
            log("Mode chant (relecture) : " + traceback.format_exc())
        return sorted(kept, key=lambda seg: seg.start)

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
        scores = {code: 0.0 for code in AUTO_CODES}      # detection auto : les 25 langues les plus fiables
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
            use_mms = self.source in MMS_SOURCES
            speech = None if use_mms else cloud_speech()
            if self.source not in AUDIO_CODES | MMS_SOURCES | {"auto"} and speech is None:
                # 18/12/2026 : langue traduite par NLLB-200 mais que ni Whisper ni Meta MMS n'ecoutent.
                raise ValueError(f"La voix en {LANG_NAMES.get(self.source, self.source)} ne peut pas encore être "
                                 "reconnue sur ce PC (ni Whisper ni Meta MMS). Cette langue est disponible en langue "
                                 "cible, ou en langue source avec les sous-titres d'un site (« Coller un lien »).")
            if self.song and speech is None and not use_mms:
                # Chant : le grand modele (deja installe pour GUELAGLOU Direct) entend bien mieux les paroles
                # (essai du 16/12 : « the Lord » au lieu de « the love », vers separes et ponctues).
                try:
                    import gpu
                    if gpu.cuda_available() and gpu.installed("large-v3-turbo"):
                        self.model_name, self.beam = "large-v3-turbo", 5
                        self.emit("status", "Mode chant : paroles écoutées avec le grand modèle (carte NVIDIA)…")
                except Exception:
                    log("Mode chant : " + traceback.format_exc())
            model, used, engine = load_tools(self.model_name, self.beam, need_whisper=speech is None and not use_mms)
            mms = None
            if use_mms:
                # Langue que Whisper ne connait pas : reconnaissance Meta MMS (modele local, environ 4 Go).
                self.emit("status", "Chargement de la reconnaissance Meta MMS… (environ 20 s la première fois)")
                import reconnaissance_mms
                if self.source not in reconnaissance_mms.supported():
                    raise ValueError(f"La reconnaissance du {LANG_NAMES.get(self.source, self.source)} n'est pas installée. "
                                     "Double-cliquez sur moteur-local\\INSTALLER_MMS.cmd (≈ 4 Go, Internet une seule fois).")
                mms = reconnaissance_mms.MMS.get()
                used = "Meta MMS"
            if speech is not None:
                used = "en ligne"
            self.model_used = used
            # Phase 2 : mode chant -> voix isolee de la musique (Demucs) si installee et permise par le reglage
            self.isolate = False
            if self.song and mms is None:
                try:
                    import separation_voix
                    if separation_voix.use_for_song():
                        separation_voix.load()               # chargement maintenant : erreur visible tout de suite
                        self.isolate = True
                        self.emit("status", "Mode chant : voix séparée de la musique (Demucs, "
                                            f"{separation_voix.device_label()}).")
                except Exception:
                    log("Mode chant (Demucs) : " + traceback.format_exc())
            container = open_media(self.path, "audio", 0)      # piste originale (la langue parlee)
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
                # Chant : la fenetre commence quelques secondes plus tot (deja traduites). Essai du 17/12 (Isaiah 6) :
                # une fenetre ouverte au milieu d'un vers (« high and lifted up ») faisait sauter a Whisper tout le
                # couplet suivant (« The train of his robe filled the temple… ») ; avec 4 s d'elan, il est entendu.
                lead = min(self.SONG_LEAD, start) if self.song and mms is None else 0.0
                audio = self.read_window(container, stream, start - lead, end)
                prompt = previous_text[-200:] if previous_text and abs(previous_end - start) < 0.5 else None
                if self.song:
                    # consigne « paroles de chant » + titre : vers separes et ponctues, vocabulaire du chant
                    prompt = f"Song lyrics. {self.title}."[:200]
                language = self.language or (None if self.source == "auto" else self.source)
                segments = info = None
                if mms is not None:
                    segments = []
                if speech is not None:
                    try:
                        segments, info = speech.transcribe(audio, language=language, initial_prompt=prompt, timeout=60)
                    except Exception as error:
                        log(f"Reconnaissance en ligne indisponible : {error}")
                        self.emit("status", f"Reconnaissance en ligne indisponible ({error}). Retour au modèle local.")
                        speech = None
                        model, used, engine = load_tools(self.model_name, self.beam)
                if speech is None and mms is None:
                    # Vocabulaire appris (noms propres vus dans de vraies transcriptions) : aide Whisper.
                    learned = {}
                    try:
                        import apprentissage
                        words = apprentissage.memoire().mots_cles(language) if language else []
                        if words:
                            learned = {"hotwords": " ".join(words)}
                    except Exception:
                        learned = {}
                    if self.song:
                        # Chant : detecteur de voix plus doux (la musique couvre la voix). Essai du 17/12 :
                        # avec le reglage normal, 17 a 52 s de chant disparaissaient ; ici les vers sortent nets.
                        learned["vad_parameters"] = SONG_VAD
                    try:
                        segments, info = model.transcribe(audio, language=language, beam_size=self.beam, vad_filter=True,
                                                          condition_on_previous_text=False, initial_prompt=prompt,
                                                          word_timestamps=True, **learned)
                    except TypeError:
                        learned.pop("hotwords", None)
                        segments, info = model.transcribe(audio, language=language, beam_size=self.beam, vad_filter=True,
                                                          condition_on_previous_text=False, initial_prompt=prompt,
                                                          word_timestamps=True, **learned)
                    segments = list(segments)
                    if self.song and prompt:
                        segments = self.without_prompt_echo(model, audio, language, prompt, segments)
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
                found = list(mms.transcribe(audio, self.language)) if mms is not None else []
                for s in segments:
                    # Phrases inventees par Whisper sur du silence, de la musique ou du bruit.
                    # (chant : les refrains se repetent et la musique baisse la confiance -> seuils plus souples)
                    if (song_suspicious(s) if self.song else suspicious_segment(s)):
                        continue
                    for a, b, piece in split_segment(s):
                        text, _ = collapse_repetitions(piece)
                        if not text or (found and text == found[-1][2] and a - found[-1][1] < 0.5):
                            continue
                        found.append((a, b, text))
                if self.song and mms is None and speech is None and model is not None:
                    found = self.song_second_chance(model, audio, language, end - start + lead, found)
                if lead:
                    # retirer l'elan : ce qui y tombe est deja traduit avec la fenetre precedente
                    found = [(max(0.0, a - lead), b - lead, text) for a, b, text in found if (a + b) / 2 - lead >= 0.2]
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
                    # (avant : seulement si 8 s etaient gardees ; les petites fenetres coupaient alors les phrases)
                    if early and early[-1][1] >= 3:
                        accepted, covered_to = early, start + early[-1][1]
                # Regrouper les morceaux d'une meme phrase : la traduction garde tout le sens.
                # MMS ne met pas de ponctuation : lignes plus courtes pour rester lisibles.
                sentences = merge_lines(accepted, 6.0, 16) if mms is not None else merge_lines(accepted)
                if self.song:
                    sentences = join_fragments(sentences)
                    sentences = [(a, b, self.lyrics.correct(text)) for a, b, text in sentences]
                translations = None
                if self.language not in (None, self.target) and sentences:
                    translations = self.translate_together([t for _, _, t in sentences])
                for number, (a, b, text) in enumerate(sentences):
                    if self.stopped:
                        break
                    learned = None
                    if self.language not in (None, self.target):
                        try:
                            import apprentissage
                            learned = apprentissage.memoire().chercher(text, self.language, self.target)
                        except Exception:
                            learned = None
                    if self.language in (None, self.target):
                        translation = text
                    elif learned:
                        translation = learned                 # appris d'une video sous-titree ou d'une correction
                    elif translations is not None:
                        translation = translations[number]
                    elif getattr(self, "cloud_only", False):
                        import cloud_ai
                        translation = cloud_ai.translate(text, self.language, self.target, history=self.recent)
                    elif self.song:
                        # Chant : phrase par phrase (le traducteur local avalait une phrase quand une ligne en
                        # contenait plusieurs) et mot repete traduit une fois (« Holy Holy » donnait « Je vous en prie »).
                        parts = [part for part in _re.split(r"(?<=[.!?])\s+", text) if part.strip()]
                        translation = " ".join(song_piece(engine, part, self.language, self.target) for part in parts)
                        engine.remember_translation(text, translation, self.language, self.target, False)
                    else:
                        translation = engine.translate_text(text, self.language, self.target, final=True) or text
                        engine.remember_translation(text, translation, self.language, self.target, False)
                        for notice in engine.take_notices() if hasattr(engine, "take_notices") else []:
                            self.emit("status", notice)
                    self.recent = (self.recent + [translation])[-4:]
                    self.emit("item", {"start": round(start + a, 3), "end": round(start + b, 3),
                                              "original": text, "translation": translation, "cible": self.target})
                    if self.song:
                        self.fix_earlier_lyrics(engine, round(start + a, 3), text)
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
        try:
            import source_lien
            source_lien.cleanup_temp()               # restes d'une session precedente (fermeture brutale)
        except Exception:
            pass
        self.events = queue.Queue()
        self.lang_names = LANG_NAMES                 # pour les autres fenetres (lien_video)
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
        # Preferences de GUELAGLOU Video (langues, volume, disposition...) : glou_video_prefs.json.
        self.prefs = load_video_prefs()
        # Petit ordinateur (moins de 6 Go ou moins de 4 coeurs) : reglage leger propose au premier lancement.
        try:
            import capacite
            self.capacity = capacite.mesurer()
            log(capacite.description())
            if self.capacity["niveau"] == "modeste" and "quality" not in self.prefs:
                self.prefs["quality"] = QUALITIES[1][0]
        except Exception:
            self.capacity = {"niveau": "moyen", "nvidia": False}
        self.sub_size = int(self.prefs.get("sub_size", 20))
        self.speed = float(self.prefs.get("speed", 1.0))
        self.tracks = []
        self.muted = False
        self.side_visible = bool(self.prefs.get("side_visible", True))
        self._segments_count = -1
        self._compact = 0
        self.reference = None          # sous-titres deja presents dans la video (cues)
        self.reference_mode = None     # "traduction" ou "transcription"
        self.reference_kind = None     # video (incrustes), piste, fichier
        self.ui_events = queue.Queue() # resultats des recherches de sous-titres (fils en arriere-plan)
        # Phase 3 : personnes qui parlent (moteur-local/locuteurs.py) - resultats du fil en arriere-plan
        self.speaker_events = queue.Queue()
        self.speaker_job = None        # threading.Event d'arret du calcul en cours
        self.speaker_turns = []        # tours de parole [(debut, fin, personne)] de la video ouverte
        self.speaker_info = {}         # {"1": {"nom": ..., "genre": ...}} (renommage, genre corrige)
        self.scout_token = None

        root.title(APP_TITLE)
        root.geometry("1280x780")
        root.minsize(900, 600)
        try:
            root.state("zoomed")
        except tk.TclError:
            pass
        if ICON.exists():
            try:
                root.iconbitmap(default=str(ICON))
            except tk.TclError:
                pass
        # Apparence GUELAGLOU : palette et mode choisis par l'utilisateur (bouton « Apparence »).
        self.T = theme.apply(root)
        ui.init_fonts(root)
        ui.follow_titlebar(root)
        theme.on_change(self.theme_changed)

        self.build_toolbar()
        # Barre de lecture et barre d'etat placees en premier en bas : toujours visibles,
        # meme sur un petit ecran (la video prend seulement la place restante).
        self.build_controls()
        # Split View : lecteur (60 %) | transcription (40 %), separateur deplacable et memorise.
        body = theme.paint(tk.PanedWindow(root, orient="horizontal", sashwidth=ui.S(root, 8), bd=0,
                                          sashrelief="flat", opaqueresize=True), bg="bg")
        body.pack(fill="both", expand=True, padx=ui.S(root, 12), pady=(ui.S(root, 4), ui.S(root, 6)))
        self.body = body
        self.build_player(body)
        self.build_side(body)
        body.bind("<ButtonRelease-1>", lambda e: self.root.after(50, self.remember_split), add="+")
        if not self.side_visible:
            body.forget(self.side)
        root.after(300, lambda: self.apply_split(self.prefs.get("split", DEFAULT_SPLIT)))

        root.bind("<space>", self.key_toggle)
        root.bind("<Left>", lambda e: self.jump(-5))
        root.bind("<Right>", lambda e: self.jump(5))
        root.bind("<Up>", lambda e: self.step_sentence(-1))
        root.bind("<Down>", lambda e: self.step_sentence(1))
        root.bind("<F11>", lambda e: self.toggle_fullscreen())
        root.bind("<F5>", lambda e: self.refresh_app())
        root.bind("<Control-F5>", lambda e: self.restart_app())
        root.bind("<Escape>", lambda e: self.toggle_fullscreen(False))
        root.bind("<Control-f>", lambda e: self.focus_search())
        root.bind("<Control-h>", self.show_works)
        root.bind("<Control-H>", self.show_works)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(15, self.tick)
        root.after(150, self.poll)
        root.after(400, self.show_ai_state)
        if initial:
            root.after(300, lambda: self.open(Path(initial)))
            root.after(400, lambda: self.resume_after_refresh(initial))
        else:
            root.after(900, self.startup_works)

    # ---- construction
    def build_toolbar(self):
        """Barre superieure : logo, import, langues source -> cible, qualite, attente, Assistant IA,
        apparence, apercu et export. Dans une fenetre etroite, les commandes secondaires passent dans « ⋯ »."""
        S = lambda px: ui.S(self.root, px)
        bar = theme.paint(tk.Frame(self.root), bg="toolbar")
        bar.pack(fill="x")
        self.toolbar = bar
        inner = theme.paint(tk.Frame(bar), bg="toolbar")
        inner.pack(fill="x", padx=S(16), pady=S(10))
        theme.paint(tk.Frame(bar, height=1), bg="border").pack(fill="x", side="bottom")
        # Logo (redessine aux couleurs de la palette) + nom.
        brand = theme.paint(tk.Frame(inner), bg="toolbar")
        brand.pack(side="left")
        self.logo = theme.logo_image(S(34), self.T)
        self.logo_label = theme.paint(tk.Label(brand, image=self.logo, bd=0), bg="toolbar")
        self.logo_label.pack(side="left")
        words = theme.paint(tk.Frame(brand), bg="toolbar")
        words.pack(side="left", padx=(S(10), S(18)))
        self.brand_words = words
        theme.paint(tk.Label(words, text=APP_TITLE, font=ui.font("card"), bd=0), bg="toolbar", fg="text").pack(anchor="w")
        theme.paint(tk.Label(words, text="Traduction · Sous-titres · Doublage", font=ui.font("tiny"), bd=0),
                    bg="toolbar", fg="muted").pack(anchor="w")
        # Droite (placee avant le reste : jamais ecrasee).
        right = theme.paint(tk.Frame(inner), bg="toolbar")
        right.pack(side="right")
        self.export_button = ui.Button(right, "Exporter ma vidéo", "download", self.export_center, variant="primary",
                                       bg="toolbar", tooltip="Vidéo, audio, sous-titres et transcription : choisissez les formats")
        self.export_button.pack(side="right")
        self.preview_button = ui.Button(right, "Aperçu de la traduction", "film", self.open_export, bg="toolbar",
                                        tooltip="Voir la vidéo avec les sous-titres incrustés, choisir le style et corriger")
        self.preview_button.pack(side="right", padx=(0, S(8)))
        self.more_button = ui.IconButton(right, "more", self.more_menu, "Plus d'options", bg="toolbar", variant="secondary")
        self.refresh_button = ui.IconButton(right, "refresh", self.refresh_app,
                                            "Actualiser (F5) : recharge la vidéo, la traduction et l'affichage sans quitter GUELAGLOU",
                                            bg="toolbar", variant="secondary")
        self.theme_button = ui.IconButton(right, "palette", lambda: theme.ThemeDialog(self.root), "Apparence et thèmes",
                                          bg="toolbar", variant="secondary")
        self.theme_button.pack(side="right", padx=(0, S(8)))
        self.ai_button = ui.Button(right, "Assistant IA", "sparkles", self.configure_ai, variant="ai", bg="toolbar",
                                   tooltip="Traduction et reconnaissance plus fluides avec un service en ligne (facultatif)")
        self.ai_button.pack(side="right", padx=(0, S(8)))
        # Attendre la traduction (interrupteur).
        self.wait_var = tk.BooleanVar(value=bool(self.prefs.get("wait", True)))
        self.wait_box = theme.paint(tk.Frame(right), bg="toolbar")
        self.wait_box.pack(side="right", padx=(0, S(16)))
        ui.Toggle(self.wait_box, self.wait_var, command=self.save_video_prefs, bg="toolbar").pack(side="left")
        wait_label = theme.paint(tk.Label(self.wait_box, text="Attendre la traduction", font=ui.font("label"), cursor="hand2"),
                                 bg="toolbar", fg="text")
        wait_label.pack(side="left", padx=(S(8), 0))
        wait_label.bind("<Button-1>", lambda e: (self.wait_var.set(not self.wait_var.get()), self.save_video_prefs()))
        ui.Tooltip(self.wait_box, "Met la lecture en pause quelques instants quand la traduction n'est pas encore prête, "
                                  "pour ne jamais voir la vidéo sans sous-titres.")
        # Gauche : importer, langues, qualite.
        self.toolbar_inner, self.brand, self.right_tools = inner, brand, right
        self.import_button = ui.Button(inner, "Importer une vidéo", "upload", self.choose, variant="outline", bg="toolbar",
                                       tooltip="Ouvrir une vidéo ou un son de votre ordinateur")
        self.import_button.pack(side="left")
        # Lien YouTube, Facebook, TikTok... (lien_video.py, yt-dlp) : aussi avec Ctrl+V sur la fenetre
        self.link_button = ui.Button(inner, "Coller un lien", "link", self.open_link, variant="outline", bg="toolbar",
                                     tooltip="Lire une vidéo à partir d'un lien (YouTube, Facebook, TikTok…) — ou Ctrl+V")
        self.link_button.pack(side="left", padx=(S(8), 0))
        # Mes travaux : videos deja traduites, gardees apres la fermeture (mes_travaux.py)
        self.works_button = ui.Button(inner, "Mes travaux", "clock", self.show_works, variant="outline", bg="toolbar",
                                      tooltip="Vos vidéos déjà traduites, à reprendre là où vous vous étiez arrêté "
                                              "(Ctrl+H)")
        self.works_button.pack(side="left", padx=(S(8), 0))
        self.root.bind("<Control-v>", self.paste_link, add="+")
        self.root.bind("<Control-V>", self.paste_link, add="+")
        langs = theme.paint(tk.Frame(inner), bg="toolbar")
        self.langs = langs
        langs.pack(side="left", padx=(S(14), 0))
        self.source = ui.Select(langs, language_choices(SOURCES), self.pref_value("source", SOURCES),
                                command=lambda v: self.settings_changed(), bg="toolbar", width=190, icon_name="mic",
                                title="Langue source (parlée dans la vidéo)")
        self.source.pack(side="left")
        ui.Tooltip(self.source, "Langue source : la langue parlée dans la vidéo")
        self.swap_button = ui.IconButton(langs, "swap", self.swap_languages, "Inverser les langues", bg="toolbar")
        self.swap_button.pack(side="left", padx=S(4))
        self.target = ui.Select(langs, language_choices(TARGETS), self.pref_value("target", TARGETS),
                                command=lambda v: self.settings_changed(), bg="toolbar", width=190, icon_name="languages",
                                title="Langue cible (traduction)")
        self.target.pack(side="left")
        ui.Tooltip(self.target, "Langue cible : la langue des sous-titres et de la voix")
        self.quality_box = theme.paint(tk.Frame(inner), bg="toolbar")
        self.quality_box.pack(side="left", padx=(S(14), 0))
        self.quality = ui.Select(self.quality_box, [(n, n) for n, *_ in QUALITIES], self.pref_value("quality", QUALITIES),
                                 command=lambda v: self.settings_changed(), bg="toolbar", width=210, icon_name="gauge",
                                 title="Qualité de traitement")
        self.quality.pack(side="left")
        ui.Tooltip(self.quality, "Qualité de traitement : précision de la reconnaissance de la parole")
        self.update_swap()
        bar.bind("<Configure>", lambda e: self.root.after_idle(self.responsive_toolbar))

    def pref_value(self, key, table):
        """Nom memorise d'une liste (langue, qualite) s'il existe encore, sinon le premier."""
        names = [entry[0] for entry in table]
        value = self.prefs.get(key)
        return value if value in names else names[0]

    def responsive_toolbar(self, force=False):
        """Fenetre etroite : on replie les commandes une a une (menu « ⋯ », icones seules...) jusqu'a ce que
        tout tienne, en mesurant la place vraiment necessaire (fonctionne a 100 %, 125 %, 150 %, 200 %)."""
        width = self.toolbar.winfo_width()
        if width < 50 or (not force and abs(width - getattr(self, "_toolbar_width", 0)) < 8):
            return
        self._toolbar_width = width
        for level in range(0, 8):
            self.toolbar_level(level)
            self.toolbar_inner.update_idletasks()
            if self.toolbar_inner.winfo_reqwidth() <= width - ui.S(self.root, 28):
                break
        self._compact = level

    def toolbar_level(self, level):
        """Applique un niveau de repli (0 = tout visible ... 7 = le plus compact)."""
        S = lambda px: ui.S(self.root, px)
        for widget in (self.brand, self.import_button, self.link_button, self.works_button, self.langs, self.quality_box):
            widget.pack_forget()
        for widget in (self.export_button, self.preview_button, self.more_button, self.refresh_button, self.theme_button,
                       self.ai_button, self.wait_box):
            widget.pack_forget()
        self.brand_words.pack_forget()
        self.brand.pack(side="left")
        if level < 5:
            self.brand_words.pack(side="left", padx=(S(10), S(18)))
        else:
            self.brand_words.pack_forget()
            self.logo_label.pack_configure(padx=(0, S(12)))
        self.import_button.set_text("" if level >= 7 else "Importer une vidéo")
        self.import_button.pack(side="left")
        self.link_button.set_text("" if level >= 6 else "Coller un lien")
        self.link_button.pack(side="left", padx=(S(8), 0))
        self.works_button.set_text("" if level >= 4 else "Mes travaux")
        self.works_button.pack(side="left", padx=(S(8), 0))
        for select in (self.source, self.target):
            select.fixed_width = 150 if level >= 6 else 190
            select.draw()
        self.langs.pack(side="left", padx=(S(14), 0))
        if level < 1:
            self.quality_box.pack(side="left", padx=(S(14), 0))
        self.export_button.set_text("Exporter" if level >= 6 else "Exporter ma vidéo")
        self.export_button.pack(side="right")
        self.preview_button.set_text("" if level >= 4 else "Aperçu de la traduction")
        self.preview_button.pack(side="right", padx=(0, S(8)))
        self.more_button.pack(side="right", padx=(0, S(8)))   # toujours visible (Redemarrer, ce qui a ete appris...)
        self.refresh_button.pack(side="right", padx=(0, S(8)))
        if level < 3:
            self.theme_button.pack(side="right", padx=(0, S(8)))
            self.ai_button.pack(side="right", padx=(0, S(8)))
        if level < 2:
            self.wait_box.pack(side="right", padx=(0, S(16)))

    def more_menu(self):
        options = []
        if self._compact >= 1:
            options.append(("quality", f"Qualité de traitement : {self.quality.get()}", "gauge"))
        if self._compact >= 2:
            options.append(("wait", ("Ne plus attendre" if self.wait_var.get() else "Attendre") + " la traduction", "hourglass"))
        options.append(("travaux", "Mes travaux (vidéos déjà traduites)", "clock"))
        options.append(("ocr", "Lire les sous-titres déjà dans la vidéo", "captions"))
        song_state = {"auto": "automatique", "oui": "activé", "non": "désactivé"}[self.prefs.get("mode_chant", "auto")]
        options.append(("chant", f"Mode chant (paroles de chansons) : {song_state}", "music"))
        try:
            import separation_voix
            isolate = {"auto": "automatique", "oui": "toujours", "non": "jamais"}[separation_voix.chant_setting()] \
                if separation_voix.installed() else "à installer"
        except Exception:
            isolate = "à installer"
        options.append(("isoler", f"Isoler la voix du chant (Demucs) : {isolate}", "music"))
        import voix_genre
        options.append(("genre", voix_genre.GENRES[voix_genre.genre()] + " pour le doublage", "mic"))
        options.append(("personnes", "Distinguer les personnes : " + self.speakers_state(), "mic"))
        options.append(("timbre", "Doublage avec la voix d'origine : " + self.timbre_state(), "mic"))
        if self.video:
            known = " (collées)" if getattr(self, "lyric_clauses", None) else ""
            options.append(("paroles", f"Traduction connue des paroles{known}…", "file-text"))
            options.append(("refaire", "Refaire la traduction de cette vidéo", "refresh"))
        options.append(("appris", "Ce que GUELAGLOU a appris", "sparkles"))
        options.append(("restart", "Redémarrer GUELAGLOU (après une mise à jour)", "refresh"))
        if self._compact >= 3:
            # Boutons replies de la barre (fenetre etroite) : EN TETE du menu (18/12/2026). En fin de liste,
            # « Apparence et thèmes » passait sous le bas visible du menu et semblait avoir disparu.
            options[0:0] = [("theme", "Apparence et thèmes", "palette"), ("ai", "Assistant IA", "sparkles")]

        def chosen(value):
            if value == "quality":
                ui.Dropdown(self.more_button, self.quality.values, self.quality.get(),
                            lambda v: (self.quality.set(v), self.settings_changed()), title="Qualité de traitement")
            elif value == "wait":
                self.wait_var.set(not self.wait_var.get())
                self.save_video_prefs()
                ui.toast(self.root, "Attente de la traduction " + ("activée." if self.wait_var.get() else "désactivée."), "info")
            elif value == "ocr":
                self.reference_choice = None
                self.start_scout(force=True)
            elif value == "appris":
                self.show_learning()
            elif value == "travaux":
                self.show_works()
            elif value == "chant":
                self.song_menu(self.more_button)
            elif value == "isoler":
                self.isolate_menu(self.more_button)
            elif value == "genre":
                self.voice_genre_menu(self.more_button)
            elif value == "personnes":
                self.speakers_menu(self.more_button)
            elif value == "timbre":
                self.timbre_menu(self.more_button)
            elif value == "paroles":
                self.ask_lyrics()
            elif value == "refaire":
                self.redo_translation()
            elif value == "restart":
                self.restart_app()
            elif value == "ai":
                self.configure_ai()
            elif value == "theme":
                theme.ThemeDialog(self.root)
        ui.Dropdown(self.more_button, options, None, chosen)

    # ---- sous-titres deja presents dans la video (fichier, piste, incrustes) et apprentissage
    def start_scout(self, force=False):
        """Cherche en arriere-plan des sous-titres deja presents ; propose ensuite de les utiliser."""
        if not self.video:
            return
        if self.reference and not force:
            self.status.set(f"Sous-titres de la vidéo utilisés ({len(self.reference)} sous-titres).")
            if is_link(self.video) and self.reference_kind in ("site", "site_auto") and not getattr(self, "site_align", None):
                self.fetch_site_align()               # sous-titres repris du cache : on recupere les reperes de temps
            if is_link(self.video):
                self.start_dub_listener(TARGETS[self.target.current()][1])
            return
        if getattr(self, "reference_choice", None) == "non" and not force:
            return
        token = object()
        self.scout_token = token
        video, duration, own = self.video, self.duration, [i["translation"] for i in self.items]
        target = TARGETS[self.target.current()][1]
        has_image = bool(self.size)

        if is_link(video):
            self.start_site_scout(token, force)
            return

        def work():
            try:
                import sous_titres_video as stv
                for path, cues in stv.find_files(video, own):
                    self.ui_events.put(("found", {"kind": "fichier", "cues": cues, "name": path.name, "force": force}, token))
                    return
                for language, cues in stv.read_tracks(video):
                    self.ui_events.put(("found", {"kind": "piste", "cues": cues, "name": language, "force": force}, token))
                    return
                if has_image and sys.platform == "win32":
                    burned, texts = stv.detect_burned(video, duration, target)
                    if burned:
                        self.ui_events.put(("found", {"kind": "video", "cues": None, "sample": texts[:2], "force": force}, token))
                        return
                if force:
                    self.ui_events.put(("none", None, token))
            except Exception as error:
                log("Sous-titres de la video : " + traceback.format_exc())
                if force:
                    self.ui_events.put(("error", str(error), token))
        threading.Thread(target=work, daemon=True).start()
        if force:
            self.status.set("Recherche de sous-titres dans la vidéo…")

    def start_dub_listener(self, target):
        """Doublage du site dans la langue cible : GUELAGLOU l'ecoute en arriere-plan et apprend ses traductions
        (doublage_site.py). Pas sur les petits ordinateurs (le calcul generait la lecture)."""
        import source_lien
        import doublage_site
        if getattr(self, "dub_listener", None):
            self.dub_listener.stopped = True
            self.dub_listener = None
        found = source_lien.dub_info(self.video, target)
        if not found or getattr(self, "capacity", {}).get("niveau") == "modeste":
            return
        track, automatic = found
        self.dub_cues, self.dub_auto, self.dub_learned = [], automatic, 0
        quality = QUALITIES[self.quality.current()]
        token = self.scout_token
        self.dub_listener = doublage_site.DubListener(self.video, track, target, self.duration, quality[1], quality[2],
                                                      self.ui_events, token, log, (load_tools, open_media, read_audio))
        self.dub_listener.start()

    def learn_from_dub(self, cues):
        """Nouveaux morceaux du doublage du site : rapproches des phrases, paires sures apprises."""
        import doublage_site
        import sous_titres_video as stv
        self.dub_cues = sorted(self.dub_cues + cues, key=lambda c: c["start"])
        items = sorted(self.items, key=lambda i: i["start"])
        learn = []
        for item, text, sure in doublage_site.pairs(items, self.dub_cues, stv.assign):
            item["doublage_site"] = text                  # garde pour comparaison (fichier de traduction)
            if sure and not self.dub_auto and not item.get("appris_doublage"):
                item["appris_doublage"] = True
                learn.append((item["original"], text))
        if learn:
            try:
                import apprentissage
                count = apprentissage.memoire().apprendre(learn, self.language or "auto", TARGETS[self.target.current()][1],
                                                          "doublage", self.video)
                self.dub_learned += count or len(learn)
                self.status.set(f"Doublage du site : {self.dub_learned} traductions apprises pour les prochaines vidéos.")
            except Exception:
                log("Apprentissage du doublage : " + traceback.format_exc())
        self.dirty = True

    def fetch_site_align(self):
        """Sous-titres du site dans la langue parlee, pour recaler les sous-titres traduits (rouverture d'une video)."""
        import source_lien
        import sous_titres_video as stv
        data = source_lien.load(self.video)
        source = SOURCES[self.source.current()][1]
        spoken = self.language or (source if source != "auto" else data.get("langue") or "")
        token = object()
        self.scout_token = token

        def work():
            for automatic_kind, pool in ((False, data.get("sous_titres") or []), (True, data.get("sous_titres_auto") or [])):
                if spoken and spoken in pool:
                    try:
                        cues = stv.drop_credits(source_lien.site_subtitles(data["page"], spoken, automatic=automatic_kind))
                        if cues:
                            self.ui_events.put(("align", cues, token))
                            return
                    except Exception:
                        log("Sous-titres de recalage : " + traceback.format_exc())
        threading.Thread(target=work, daemon=True).start()

    def start_site_scout(self, token, force=False):
        """Video en ligne : sous-titres et doublages proposes par le site (YouTube...).
        - sous-titres ecrits par l'auteur dans la langue cible -> traduction de reference + apprentissage ;
        - sous-titres ecrits dans la langue parlee -> vocabulaire (noms propres...) pour la reconnaissance ;
        - sous-titres traduits automatiquement par le site -> proposes, jamais appris ;
        - doublage du site dans la langue cible -> propose comme piste son."""
        import source_lien
        import sous_titres_video as stv
        data = source_lien.load(self.video)
        target = TARGETS[self.target.current()][1]
        source = SOURCES[self.source.current()][1]
        spoken = self.language or (source if source != "auto" else data.get("langue") or "")
        manual, automatic = set(data.get("sous_titres") or []), set(data.get("sous_titres_auto") or [])
        dubs = source_lien.dub_tracks(self.video)
        page = data["page"]
        if target in dubs and not getattr(self, "dub_offered", None) == self.video:
            self.dub_offered = self.video
            self.ui_events.put(("site_dub", {"track": dubs[target], "language": target}, token))
        self.start_dub_listener(target)

        def spoken_cues():
            """Sous-titres du site dans la langue parlee (ecrits, sinon automatiques) : servent a recaler le temps."""
            for automatic_kind in (False, True):
                pool = automatic if automatic_kind else manual
                if spoken and spoken in pool:
                    try:
                        return stv.drop_credits(source_lien.site_subtitles(page, spoken, automatic=automatic_kind))
                    except Exception:
                        log("Sous-titres de recalage : " + traceback.format_exc())
            return None

        def work():
            try:
                if target in manual:
                    cues = stv.drop_credits(source_lien.site_subtitles(page, target))
                    if cues:
                        self.ui_events.put(("found", {"kind": "site", "cues": cues, "name": LANG_NAMES.get(target, target),
                                                      "force": force, "align": spoken_cues()}, token))
                        return
                if spoken and spoken in manual and spoken != target:
                    cues = source_lien.site_subtitles(page, spoken)
                    if cues:
                        self.ui_events.put(("vocab", {"cues": cues, "language": spoken}, token))
                if target in automatic and target != (data.get("langue") or spoken):
                    self.ui_events.put(("found", {"kind": "site_auto", "cues": None, "name": LANG_NAMES.get(target, target),
                                                  "force": force, "page": page, "language": target}, token))
                    return
                if force:
                    self.ui_events.put(("none", None, token))
            except Exception as error:
                log("Sous-titres du site : " + traceback.format_exc())
                if isinstance(error, source_lien.SiteBusy):
                    # le site demande de patienter : nouvel essai automatique plus tard, sans fenetre bloquante
                    self.ui_events.put(("busy", {"message": str(error),
                                                 "retry": lambda: self.start_site_scout(self.scout_token, force)}, token))
                elif force:
                    self.ui_events.put(("error", str(error), token))
        threading.Thread(target=work, daemon=True).start()
        if force:
            self.status.set("Recherche des sous-titres proposés par le site…")

    def handle_reference(self, kind, data):
        if kind == "none":
            ui.message(self.root, "info", "Aucun sous-titre trouvé",
                       "GUELAGLOU n'a trouvé ni sous-titres incrustés dans l'image, ni piste, ni fichier .srt à côté de la vidéo.")
            return
        if kind == "busy" or (kind == "error" and ("429" in str(data) or "Too Many Requests" in str(data))):
            # 18/12/2026 : plus de fenetre bloquante a chaque refus du site. Un message discret (une fois par video),
            # la barre d'etat, et un nouvel essai automatique apres la pause (3 essais au plus par video).
            import source_lien
            wait = max(60.0, source_lien.site_busy_remaining()) + 15
            retry = data.get("retry") if isinstance(data, dict) else None
            video = self.video
            tries = getattr(self, "site_busy_tries", {})
            self.site_busy_tries = tries
            tries[video] = tries.get(video, 0) + 1
            if tries[video] == 1:
                ui.toast(self.root, "YouTube demande de patienter : ses sous-titres arriveront plus tard. "
                                    "La traduction GUELAGLOU continue.", "info", 6000)
            if retry and tries[video] <= 3:
                self.status.set(f"Sous-titres du site : YouTube demande de patienter, nouvel essai dans "
                                f"{int(wait // 60) + 1} min. La traduction GUELAGLOU continue.")
                self.root.after(int(wait * 1000), lambda: retry() if self.video == video else None)
            else:
                self.status.set("Sous-titres du site indisponibles pour l'instant (YouTube limite les demandes). "
                                "La traduction GUELAGLOU continue ; réessayez plus tard par le menu « ⋯ ».")
            log("Sous-titres du site : le site demande de patienter (" + str(data if not isinstance(data, dict)
                                                                          else data.get("message")) + ")")
            return
        if kind == "error":
            ui.message(self.root, "error", "Lecture des sous-titres impossible",
                       "Les sous-titres de la vidéo n'ont pas pu être lus.", details=data)
            return
        if kind == "progress":
            self.status.set(f"Lecture des sous-titres de la vidéo : {int(data * 100)} %")
            return
        if kind == "cues":
            self.site_align = data.get("align")
            self.use_reference(data["cues"], data["kind"])
            return
        if kind == "dub":
            self.learn_from_dub(data)
            return
        if kind == "align":
            import sous_titres_video as stv
            self.site_align = data
            self.reference = stv.drop_credits(self.reference or [])
            self.apply_reference_to()
            self.show_subtitle(force=True)
            return
        if kind == "vocab":
            # sous-titres de l'auteur dans la langue parlee : noms propres et mots rares pour la reconnaissance
            try:
                import apprentissage
                apprentissage.memoire().apprendre_vocabulaire([c["text"] for c in data["cues"]], data["language"] or "auto")
                ui.toast(self.root, "Sous-titres du site lus : GUELAGLOU a appris le vocabulaire de la vidéo.", "info")
            except Exception:
                log("Vocabulaire du site : " + traceback.format_exc())
            return
        if kind == "site_dub":
            choice = ui.message(self.root, "question", "Le site propose un doublage",
                                f"Cette vidéo a une voix en {LANG_NAMES.get(data['language'], data['language'])} proposée par le "
                                "site. Voulez-vous l'écouter à la place de la voix d'origine ? (Les sous-titres GUELAGLOU restent "
                                "affichés ; vous pouvez changer de piste à tout moment dans « Piste son ».)",
                                buttons=[("Garder la voix d'origine", "secondary"), ("Écouter le doublage", "primary")])
            if choice == "Écouter le doublage":
                self.track_select.set(data["track"])
                self.track_changed(data["track"])
            return
        if data["kind"] == "site_auto":
            choice = ui.message(self.root, "question", "Le site propose une traduction automatique",
                                f"Le site propose des sous-titres traduits automatiquement en "
                                f"{data.get('name', '')}. GUELAGLOU peut les afficher à la place de sa propre traduction "
                                "(ils ne seront pas appris : ils peuvent contenir des erreurs).",
                                buttons=[("Garder la traduction GUELAGLOU", "secondary"), ("Afficher ceux du site", "primary")])
            if choice != "Afficher ceux du site":
                self.reference_choice = "non"
                return
            self.reference_choice = "oui"
            token, page, language = self.scout_token, data["page"], data["language"]

            def work():
                import source_lien
                try:
                    cues = source_lien.site_subtitles(page, language, automatic=True)
                    self.ui_events.put(("cues", {"cues": cues, "kind": "site_auto", "align": None}, token))
                except source_lien.SiteBusy as error:
                    # nouvel essai automatique quand la pause demandee par le site est finie
                    self.ui_events.put(("busy", {"message": str(error),
                                                 "retry": lambda: threading.Thread(target=work, daemon=True).start()},
                                        token))
                except Exception as error:
                    self.ui_events.put(("error", str(error), token))
            threading.Thread(target=work, daemon=True).start()
            self.status.set("Récupération des sous-titres du site…")
            return
        where = {"video": "incrustés dans l'image", "piste": "dans une piste du fichier",
                 "fichier": f"dans le fichier « {data.get('name', '')} »",
                 "site": f"sur le site (écrits par l'auteur, en {data.get('name', '')})"}[data["kind"]]
        sample = (" Exemple : « " + data["sample"][0] + " »") if data.get("sample") else ""
        choice = ui.message(self.root, "question", "Cette vidéo a déjà des sous-titres",
                            f"Des sous-titres sont présents {where}.{sample} GUELAGLOU peut les utiliser : vous verrez exactement "
                            "le même texte que la vidéo, et GUELAGLOU apprendra de ces traductions pour les prochaines vidéos.",
                            buttons=[("Garder la traduction GUELAGLOU", "secondary"), ("Utiliser les sous-titres de la vidéo", "primary")])
        if choice != "Utiliser les sous-titres de la vidéo":
            self.reference_choice = "non"
            self.dirty = True
            return
        self.reference_choice = "oui"
        if data["cues"] is not None:
            self.site_align = data.get("align")
            self.use_reference(data["cues"], data["kind"])
            return
        token, video, duration = self.scout_token, self.video, self.duration
        target = TARGETS[self.target.current()][1]

        def work():
            try:
                import sous_titres_video as stv
                cues = stv.read_burned(video, duration, target,
                                       progress=lambda f: self.ui_events.put(("progress", f, token)))
                self.ui_events.put(("cues", {"cues": cues, "kind": "video"}, token))
            except Exception as error:
                log("OCR : " + traceback.format_exc())
                self.ui_events.put(("error", str(error), token))
        threading.Thread(target=work, daemon=True).start()
        self.status.set("Lecture des sous-titres de la vidéo : 0 %")

    def use_reference(self, cues, kind):
        """Utilise les sous-titres de la video : traduction (ou transcription) + apprentissage."""
        import sous_titres_video as stv
        if not cues:
            ui.message(self.root, "info", "Aucun sous-titre lisible", "Les sous-titres de la vidéo n'ont pas pu être lus.")
            return
        self.reference, self.reference_kind = cues, kind
        texts = [c["text"] for c in cues]
        self.reference_mode = "transcription" if stv.same_language(texts, [i["original"] for i in self.items]) else "traduction"
        learned = 0
        if self.reference_mode == "traduction":
            learned = self.apply_reference_to()
        else:
            try:
                import apprentissage
                apprentissage.memoire().apprendre_vocabulaire(texts, self.language or "auto")
            except Exception:
                pass
        self.dirty = True
        self.save_cache(force=True)
        self.transcript.relayout()
        self.show_subtitle(force=True)
        if self.reference_mode == "traduction":
            self.status.set(f"Sous-titres de la vidéo utilisés : {len(cues)} sous-titres, {learned} phrases apprises.")
            ui.toast(self.root, f"Sous-titres de la vidéo utilisés. GUELAGLOU a appris {learned} traductions.")
        else:
            self.status.set("Les sous-titres de la vidéo sont dans la langue parlée : GUELAGLOU a appris leur vocabulaire.")
            ui.toast(self.root, "Vocabulaire de la vidéo appris (noms propres, mots rares).", "info")

    def apply_reference_to(self, item=None):
        """Remplace les traductions par les sous-titres de la video (chaque sous-titre va a une seule phrase).
        Lecture douteuse sur la plus grande partie d'une phrase : la traduction GUELAGLOU est gardee (le texte de la
        video reste note dans item["sous_titre_video"]). Seules les phrases lues proprement sont apprises.
        item : la phrase qui vient d'arriver (pas encore dans la liste) ; None = toutes les phrases."""
        import sous_titres_video as stv
        items = sorted(self.items + ([item] if item is not None else []), key=lambda i: i["start"])
        learned, pairs = 0, []
        reference = self.reference
        if self.reference_kind in ("site", "site_auto") and getattr(self, "site_align", None) and len(items) >= 3:
            # Sous-titres d'un site parfois decales (ex. une traduction faite pour une autre version de la video) :
            # 1) ecart entre la piste traduite et la piste de la langue parlee du meme site ;
            # 2) ecart entre la piste de la langue parlee et les phrases reconnues par GUELAGLOU.
            if getattr(self, "track_offset", None) is None:
                self.track_offset = stv.track_offset(self.reference, self.site_align)
            offset = stv.estimate_offset(self.site_align, items)
            self.reference_offset = (offset or 0.0) + self.track_offset
        offset = getattr(self, "reference_offset", 0.0) or 0.0
        if self.reference_kind in ("site", "site_auto") and abs(offset) > 0.3:
            reference = stv.shifted(reference, offset)
        for current, (text, clean_part, all_clean) in zip(items, stv.reference_for(items, reference)):
            if current.get("modifie"):
                continue                           # une correction faite a la main n'est jamais ecrasee
            if "traduction_glou" not in current:
                current["traduction_glou"] = current["translation"]
            current["sous_titre_video"] = text
            if text and clean_part >= 0.85:
                current["translation"], current["source_traduction"] = text, self.reference_kind
            else:
                current["translation"] = current["traduction_glou"]
                current.pop("source_traduction", None)
            if text and self.reference_kind != "site_auto" and (self.reference_kind != "video" or all_clean):
                pairs.append((current["original"], text))
        if pairs:
            try:
                import apprentissage
                origin = {"video": "video", "piste": "piste", "fichier": "fichier", "site": "site"}.get(self.reference_kind, "video")
                learned = apprentissage.memoire().apprendre(pairs, self.language or "auto",
                                                            TARGETS[self.target.current()][1], origin, self.video)
            except Exception:
                log("Apprentissage : " + traceback.format_exc())
        if item is None:
            self.transcript.relayout()
        return learned

    def show_learning(self):
        try:
            import apprentissage
            stats = apprentissage.memoire().statistiques()
        except Exception as error:
            ui.message(self.root, "error", "Mémoire d'apprentissage indisponible", str(error))
            return
        paires = stats["paires"]
        total = sum(paires.values())
        detail = ", ".join(f"{n} {apprentissage.ORIGINES.get(o, o)}" for o, n in paires.items()) or "rien pour l'instant"
        choice = ui.message(self.root, "info", "Ce que GUELAGLOU a appris",
                            f"{total} traductions apprises ({detail}) et {stats['vocabulaire']} mots de vocabulaire. "
                            "Elles sont reprises automatiquement dans les prochaines vidéos ; le vocabulaire aide la "
                            "reconnaissance de la parole. Tout reste sur ce PC.",
                            buttons=[("Fermer", "secondary"), ("Exporter le corpus", "primary")])
        if choice == "Exporter le corpus":
            path = filedialog.asksaveasfilename(parent=self.root, title="Exporter ce que GUELAGLOU a appris",
                                                defaultextension=".tsv", initialfile="GUELAGLOU-corpus.tsv",
                                                filetypes=[("Tableau TSV", "*.tsv"), ("JSON Lines", "*.jsonl")])
            if path:
                count = apprentissage.memoire().corpus(path)
                ui.toast(self.root, f"Corpus exporté : {count} paires.")

    def swap_languages(self):
        """Inverse langue source et langue cible quand les deux langues existent dans les deux listes."""
        source_code = SOURCES[self.source.current()][1]
        target_code = TARGETS[self.target.current()][1]
        new_source = next((n for n, c in SOURCES if c == target_code), None)
        new_target = next((n for n, c in TARGETS if c == source_code), None)
        if source_code == "auto" or not new_source or not new_target:
            ui.toast(self.root, "Inversion impossible : choisissez d'abord une langue source précise "
                                "présente dans les deux listes.", "warning", 4200)
            return
        self.source.set(new_source)
        self.target.set(new_target)
        self.settings_changed()

    def update_swap(self):
        source_code = SOURCES[self.source.current()][1]
        target_code = TARGETS[self.target.current()][1]
        possible = source_code != "auto" and any(c == target_code for _, c in SOURCES) and any(c == source_code for _, c in TARGETS)
        self.swap_button.set_enabled(possible)

    # Zone de la video (carte sombre arrondie) et sous-titres sous l'image.
    def build_player(self, body):
        S = lambda px: ui.S(self.root, px)
        player = theme.paint(tk.Frame(body), bg="bg")
        body.add(player, stretch="always", minsize=S(420))
        self.player = player
        card = ui.Card(player, padding=6, radius=16, fill="video", shadow=False, stretch=True)
        card.pack(fill="both", expand=True)
        self.player_card = card
        self.screen = vui.VideoScreen(card.body, on_click=lambda: self.choose() if self.video is None else self.toggle(),
                                      on_double=self.toggle_fullscreen)
        self.screen.pack(fill="both", expand=True)
        self.screen.bind("<Configure>", self.resized, add="+")
        self.screen.bind("<<ZoomChanged>>", lambda e: self.zoom_changed())
        self.screen.show_placeholder()
        # Commandes flottantes de l'ecran (zoom, cadre du format, zones de securite).
        tools = theme.paint(tk.Frame(self.screen), bg="video")
        self.screen_tools = tools
        ui.IconButton(tools, "zoom-out", lambda: self.screen.set_zoom(self.screen.zoom / 1.25), "Dézoomer",
                      size="sm", variant="secondary", bg="video").pack(side="left")
        self.zoom_label = theme.paint(tk.Label(tools, text="100 %", font=ui.font("tiny"), width=5), bg="video", fg="video_text")
        self.zoom_label.pack(side="left")
        ui.IconButton(tools, "zoom-in", lambda: self.screen.set_zoom(self.screen.zoom * 1.25),
                      "Zoomer (ou Ctrl + molette) ; glissez l'image pour la déplacer", size="sm", variant="secondary",
                      bg="video").pack(side="left")
        ui.IconButton(tools, "crop", self.frame_menu, "Aperçu d'un format de sortie (9:16, 1:1, 4:5...)", size="sm",
                      variant="secondary", bg="video").pack(side="left", padx=(S(8), 0))
        ui.IconButton(tools, "layers", self.safe_menu, "Afficher les zones de sécurité des réseaux sociaux", size="sm",
                      variant="secondary", bg="video").pack(side="left", padx=(S(4), 0))
        ui.IconButton(tools, "maximize", self.toggle_fullscreen, "Plein écran (F11)", size="sm", variant="secondary",
                      bg="video").pack(side="left", padx=(S(8), 0))
        self.screen.create_window(0, 0, window=tools, anchor="ne", tags="tools")
        self.screen.bind("<Configure>", lambda e: self.screen.coords("tools", e.width - S(10), S(10)), add="+")
        # Sous-titres sous l'image (dans la carte sombre).
        sub_font = ui._families.get("display-bold", "Segoe UI")
        self.subtitle = theme.paint(tk.Label(card.body, font=(sub_font, self.sub_size, "bold"), wraplength=900,
                                             justify="center", text="", height=2), bg="video")
        self.subtitle.configure(fg=SUB_COLOR)
        self.subtitle.pack(fill="x", pady=(S(8), 0))
        self.original = theme.paint(tk.Label(card.body, font=ui.font("small"), wraplength=900, justify="center", text=""),
                                    bg="video")
        self.original.configure(fg=SUB_ORIGINAL)
        self.original.pack(fill="x", pady=(0, S(8)))

    # Panneau de droite : transcription en cartes, recherche, copie, suivi de la lecture.
    def build_side(self, body):
        S = lambda px: ui.S(self.root, px)
        side = theme.paint(tk.Frame(body), bg="bg")
        body.add(side, minsize=S(300), width=S(480))
        self.side = side
        card = ui.Card(side, padding=14, radius=16, stretch=True)
        card.pack(fill="both", expand=True)
        b = card.body
        head = theme.paint(tk.Frame(b), bg="surface")
        head.pack(fill="x")
        ui.IconButton(head, "copy", self.copy_all, "Copier toute la transcription", bg="surface",
                      variant="secondary").pack(side="right")
        ui.IconButton(head, "panel", self.toggle_side, "Masquer la transcription (agrandit le lecteur)",
                      bg="surface", variant="secondary").pack(side="right", padx=(0, S(6)))
        words = theme.paint(tk.Frame(head), bg="surface")
        words.pack(side="left", fill="x", expand=True)
        theme.paint(tk.Label(words, text="Transcription", font=ui.font("section"), anchor="w"), bg="surface", fg="text").pack(fill="x")
        hint = theme.paint(tk.Label(words, text="Cliquez une phrase pour y aller · double-clic pour la corriger",
                                    font=ui.font("small"), anchor="w", justify="left"), bg="surface", fg="muted")
        hint.pack(fill="x")
        words.bind("<Configure>", lambda e: hint.configure(wraplength=max(120, e.width)))
        # recherche
        search = theme.paint(tk.Frame(b), bg="surface")
        search.pack(fill="x", pady=(S(12), S(8)))
        box = ui.Card(search, padding=0, radius=10, fill="surface2", bg="surface", shadow=False)
        box.pack(side="left", fill="x", expand=True)
        inner = box.body
        self._search_icon = ui.icon("search", S(16), self.T["muted"])
        icon_label = theme.paint(tk.Label(inner, image=self._search_icon, bd=0), bg="surface2")
        icon_label.pack(side="left", padx=(S(10), S(4)), pady=S(7))
        self.search_var = tk.StringVar()
        self.search_entry = theme.paint(tk.Entry(inner, textvariable=self.search_var, relief="flat", bd=0,
                                                 font=ui.font("body"), highlightthickness=0),
                                        bg="surface2", fg="text", insertbackground="text")
        self.search_entry.pack(side="left", fill="x", expand=True, pady=S(7))
        self.search_entry.bind("<KeyRelease>", lambda e: self.search_changed() if e.keysym not in ("Return", "Escape") else None)
        self.search_entry.bind("<Return>", lambda e: self.search_step(1))
        self.search_entry.bind("<Escape>", lambda e: (self.search_var.set(""), self.search_changed()))
        self.search_count = theme.paint(tk.Label(inner, text="", font=ui.font("tiny")), bg="surface2", fg="muted")
        self.search_count.pack(side="left", padx=(S(4), S(8)))
        ui.IconButton(search, "chevron-up", lambda: self.search_step(-1), "Résultat précédent", size="sm",
                      bg="surface").pack(side="left", padx=(S(6), 0))
        ui.IconButton(search, "chevron-down", lambda: self.search_step(1), "Résultat suivant (Entrée)", size="sm",
                      bg="surface").pack(side="left")
        # options d'affichage
        options = theme.paint(tk.Frame(b), bg="surface")
        options.pack(fill="x", pady=(0, S(8)))
        self.show_source = tk.BooleanVar(value=bool(self.prefs.get("show_source", True)))
        ui.Toggle(options, self.show_source, command=self.source_toggled, bg="surface").pack(side="left")
        label = theme.paint(tk.Label(options, text="Afficher aussi le texte original", font=ui.font("label"), cursor="hand2"),
                            bg="surface", fg="text")
        label.pack(side="left", padx=(S(8), 0))
        label.bind("<Button-1>", lambda e: (self.show_source.set(not self.show_source.get()), self.source_toggled()))
        # liste
        holder = theme.paint(tk.Frame(b), bg="surface")
        holder.pack(fill="both", expand=True)
        self.transcript = vui.TranscriptList(holder, self)
        self.transcript.pack(fill="both", expand=True)
        self.transcript.on_user_scroll = self.manual_scroll
        self.follow_button = ui.Button(holder, "Suivre la lecture", "follow", self.resume_follow, variant="primary",
                                       size="sm", bg="surface")
        self.progress_label = theme.paint(tk.Label(b, text="", font=ui.font("small"), wraplength=S(420), justify="left",
                                                   anchor="w"), bg="surface", fg="muted")
        self.progress_label.pack(fill="x", pady=(S(10), 0))

    # Couleurs de la transcription : gerees par TranscriptList (cartes) selon le theme.
    def style_transcript(self, t):
        self.transcript.retheme(t)

    # Palette ou mode change (fenetre Apparence) : on repeint ce qui n'est pas automatique.
    def theme_changed(self, t):
        self.T = t
        self.logo = theme.logo_image(ui.S(self.root, 34), t)
        self.logo_label.configure(image=self.logo)
        self._search_icon = ui.icon("search", ui.S(self.root, 16), t["muted"])
        try:
            self.search_entry.master.winfo_children()[0].configure(image=self._search_icon)
        except Exception:
            pass
        self.draw_coverage()

    # Barre de lecture : frise, commandes groupees (navigation, lecture, son, affichage, synchro, voix).
    def build_controls(self):
        S = lambda px: ui.S(self.root, px)
        self.status = tk.StringVar(value="Prêt. Importez une vidéo de votre ordinateur.")
        status = theme.paint(tk.Frame(self.root), bg="status")
        status.pack(side="bottom", fill="x")
        theme.paint(tk.Label(status, textvariable=self.status, anchor="w", font=ui.font("small"), padx=S(16), pady=S(4)),
                    bg="status", fg="muted").pack(side="left", fill="x", expand=True)
        bar = theme.paint(tk.Frame(self.root), bg="toolbar")
        bar.pack(side="bottom", fill="x")
        theme.paint(tk.Frame(bar, height=1), bg="border").pack(fill="x", side="top")
        self.controls = bar
        self.position_var = tk.DoubleVar(value=0)
        self.timeline = vui.Timeline(bar, self.timeline_seek, self.timeline_drag)
        self.timeline.pack(fill="x", padx=S(10), pady=(S(6), 0))
        row = theme.paint(tk.Frame(bar), bg="toolbar")
        row.pack(fill="x", padx=S(14), pady=(S(2), S(10)))
        # navigation + lecture
        nav = theme.paint(tk.Frame(row), bg="toolbar")
        nav.pack(side="left")
        ui.IconButton(nav, "prev", lambda: self.step_sentence(-1), "Phrase précédente (↑)", bg="toolbar").pack(side="left")
        ui.IconButton(nav, "back10", lambda: self.jump(-10), "Reculer de 10 secondes", bg="toolbar").pack(side="left", padx=(S(2), 0))
        self.play_button = ui.Button(nav, "", "play", self.toggle, variant="primary", size="xl", bg="toolbar",
                                     radius=26, tooltip="Lecture / pause (barre d'espace)")
        self.play_button.pack(side="left", padx=S(8))
        ui.IconButton(nav, "fwd10", lambda: self.jump(10), "Avancer de 10 secondes", bg="toolbar").pack(side="left", padx=(0, S(2)))
        ui.IconButton(nav, "next", lambda: self.step_sentence(1), "Phrase suivante (↓)", bg="toolbar").pack(side="left")
        self.time_label = theme.paint(tk.Label(row, text="00:00 / 00:00", font=ui.font("mono")), bg="toolbar", fg="text")
        self.time_label.pack(side="left", padx=(S(16), 0))
        # droite : son | vitesse, sous-titres, taille | piste, synchro, voix | disposition, plein ecran
        right = theme.paint(tk.Frame(row), bg="toolbar")
        right.pack(side="right")

        self.controls_right = right
        self.separators = []

        def separator():
            line = theme.paint(tk.Frame(right, width=1, height=S(24)), bg="border")
            self.separators.append(line)
            line.pack(side="left", padx=S(10))
        self.mute_button = ui.IconButton(right, "volume", self.toggle_mute, "Couper / remettre le son", bg="toolbar")
        self.mute_button.pack(side="left")
        self.volume = ui.Slider(right, 0, 1000, command=lambda v: self.volume_changed(), length=100, bg="toolbar")
        self.volume.set(self.prefs.get("volume", 800), notify=False)
        self.volume.pack(side="left", padx=(S(2), 0))
        separator()
        self.speed_select = ui.Select(right, SPEEDS, self.speed if self.speed in dict(SPEEDS) else 1.0,
                                      command=self.speed_changed, bg="toolbar", size="sm", width=78, title="Vitesse de lecture")
        self.speed_select.pack(side="left")
        ui.Tooltip(self.speed_select, "Vitesse de lecture")
        self.display = ui.Select(right, [(i, n) for i, n in enumerate(DISPLAY)], int(self.prefs.get("display", 0)) % len(DISPLAY),
                                 command=lambda v: (self.show_subtitle(force=True), self.save_video_prefs()), bg="toolbar",
                                 size="sm", width=196, icon_name="captions", title="Sous-titres affichés")
        self.display.pack(side="left", padx=(S(6), 0))
        self.size_box = theme.paint(tk.Frame(right), bg="toolbar")
        self.size_box.pack(side="left", padx=(S(6), 0))
        ui.IconButton(self.size_box, "minus", lambda: self.font_step(-2), "Réduire la taille des sous-titres", size="sm",
                      bg="toolbar").pack(side="left")
        ui.IconButton(self.size_box, "type", lambda: self.font_step(0), "Taille des sous-titres (cliquez pour revenir à 20)",
                      size="sm", bg="toolbar").pack(side="left")
        ui.IconButton(self.size_box, "plus", lambda: self.font_step(2), "Agrandir les sous-titres", size="sm",
                      bg="toolbar").pack(side="left")
        separator()
        self.track_select = ui.Select(right, [(0, "Piste 1")], 0, command=self.track_changed, bg="toolbar", size="sm",
                                      width=124, icon_name="music", title="Piste audio")
        self.track_select.pack(side="left")
        ui.Tooltip(self.track_select, "Piste audio de la vidéo (si elle en a plusieurs)")
        sync = theme.paint(tk.Frame(right), bg="toolbar")
        sync.pack(side="left", padx=(S(8), 0))
        self.sync_box = sync
        ui.IconButton(sync, "minus", lambda: self.shift_sync(-0.25), "Sous-titres et voix : 0,25 s plus tôt", size="sm",
                      bg="toolbar").pack(side="left")
        self.sync_label = theme.paint(tk.Label(sync, text="+0.00 s", font=ui.font("mono"), width=7), bg="toolbar", fg="text")
        self.sync_label.pack(side="left")
        ui.Tooltip(self.sync_label, "Synchronisation des sous-titres et de la voix")
        ui.IconButton(sync, "plus", lambda: self.shift_sync(0.25), "Sous-titres et voix : 0,25 s plus tard", size="sm",
                      bg="toolbar").pack(side="left")
        self.voice_mode = ui.Select(right, [(i, n) for i, n in enumerate(VOICE_MODES)], 0,
                                    command=lambda v: self.voice_changed(), bg="toolbar", size="sm", width=200,
                                    icon_name="mic", title="Voix de doublage en direct")
        self.voice_mode.pack(side="left", padx=(S(8), 0))
        separator()
        self.settings_button = ui.IconButton(right, "sliders", self.playback_menu, "Réglages de lecture", bg="toolbar")
        self.layout_button = ui.IconButton(right, "layout", self.layout_menu, "Disposition : lecteur / transcription",
                                           bg="toolbar")
        self.layout_button.pack(side="left")
        self.full_button = ui.IconButton(right, "maximize", self.toggle_fullscreen, "Plein écran (F11)", bg="toolbar")
        self.full_button.pack(side="left", padx=(S(2), 0))
        self.controls_row = row
        self._controls_width = 0
        self.controls_level = 0
        row.bind("<Configure>", lambda e: self.root.after_idle(self.responsive_controls))

    def responsive_controls(self, force=False):
        """Barre de lecture etroite : voix, synchro, vitesse et taille passent dans « Réglages de lecture »."""
        width = self.controls_row.winfo_width()
        if width < 50 or (not force and abs(width - self._controls_width) < 8):
            return
        self._controls_width = width
        for level in range(0, 7):
            self.controls_layout(level)
            self.controls_row.update_idletasks()
            if self.controls_row.winfo_reqwidth() <= width:
                break
        self.controls_level = level

    def controls_layout(self, level):
        S = lambda px: ui.S(self.root, px)
        right = self.controls_right
        for child in right.winfo_children():
            child.pack_forget()
        sep = iter(self.separators)
        self.mute_button.pack(side="left")
        self.volume.length = 70 if level >= 5 else 100
        self.volume.draw()
        self.volume.pack(side="left", padx=(S(2), 0))
        next(sep).pack(side="left", padx=S(10))
        if level < 4:
            self.speed_select.pack(side="left", padx=(0, S(6)))
        self.display.fixed_width = 150 if level >= 5 else 196
        self.display.draw()
        self.display.pack(side="left")
        if level < 6:
            self.size_box.pack(side="left", padx=(S(6), 0))
        next(sep).pack(side="left", padx=S(10))
        if len(self.tracks) > 1 and level < 1:
            self.track_select.pack(side="left", padx=(0, S(8)))
        if level < 3:
            self.sync_box.pack(side="left", padx=(0, S(8)))
        if level < 2:
            self.voice_mode.pack(side="left")
        if level >= 1:
            self.settings_button.pack(side="left")
        next(sep).pack(side="left", padx=S(10))
        self.layout_button.pack(side="left")
        self.full_button.pack(side="left", padx=(S(2), 0))

    def playback_menu(self):
        """Commandes repliees de la barre de lecture (fenetre etroite)."""
        level = self.controls_level
        options = []
        if level >= 4:
            options.append(("speed", f"Vitesse de lecture : {dict(SPEEDS)[self.speed]}", "gauge"))
        if level >= 6:
            options.append(("size", f"Taille des sous-titres : {self.sub_size}", "type"))
        if len(self.tracks) > 1:
            options.append(("track", f"Piste audio : {self.track_select.get() + 1}", "music"))
        if level >= 3:
            options.append(("sync", f"Synchronisation : {self.sync_offset:+.2f} s", "clock"))
        if level >= 2:
            options.append(("voice", VOICE_MODES[self.voice_mode.current()], "mic"))
        anchor = self.settings_button

        def chosen(value):
            if value == "speed":
                ui.Dropdown(anchor, SPEEDS, self.speed, lambda v: (self.speed_select.set(v), self.speed_changed(v)),
                            title="Vitesse de lecture")
            elif value == "size":
                ui.Dropdown(anchor, [(-2, "Plus petits", "minus"), (0, "Taille normale (20)", "type"), (2, "Plus grands", "plus")],
                            None, self.font_step, title="Taille des sous-titres")
            elif value == "track":
                ui.Dropdown(anchor, self.track_select.values, self.track_select.get(),
                            lambda v: (self.track_select.set(v), self.track_changed(v)), title="Piste audio")
            elif value == "sync":
                ui.Dropdown(anchor, [(-0.5, "0,5 s plus tôt"), (-0.25, "0,25 s plus tôt"), (0, "Réglage d'origine"),
                                     (0.25, "0,25 s plus tard"), (0.5, "0,5 s plus tard")], None,
                            lambda v: self.shift_sync(v) if v else self.shift_sync(-self.sync_offset), title="Synchronisation")
            elif value == "voice":
                ui.Dropdown(anchor, self.voice_mode.values, self.voice_mode.get(),
                            lambda v: (self.voice_mode.set(v), self.voice_changed()), title="Voix de doublage en direct")
        ui.Dropdown(anchor, options, None, chosen, title="Réglages de lecture")

    # ---- disposition (Split View)
    def apply_split(self, ratio):
        """Place le separateur : ratio = part de la largeur donnee au lecteur."""
        if not self.side_visible:
            return
        self.root.update_idletasks()
        width = self.body.winfo_width()
        if width > 100:
            try:
                self.body.sash_place(0, int(width * max(0.2, min(0.85, ratio))), 0)
            except tk.TclError:
                pass

    def remember_split(self):
        if not self.side_visible:
            return
        try:
            x = self.body.sash_coord(0)[0]
        except tk.TclError:
            return
        width = max(1, self.body.winfo_width())
        ratio = round(x / width, 3)
        if abs(ratio - self.prefs.get("split", DEFAULT_SPLIT)) > 0.01:
            self.prefs["split"] = ratio
            self.prefs["split_user"] = True
            self.save_video_prefs()

    def toggle_side(self, show=None):
        show = (not self.side_visible) if show is None else show
        if show == self.side_visible:
            return
        self.side_visible = show
        if show:
            self.body.add(self.side, minsize=ui.S(self.root, 300), width=ui.S(self.root, 480))
            self.root.after(60, lambda: self.apply_split(self.prefs.get("split", DEFAULT_SPLIT)))
        else:
            self.body.forget(self.side)
        self.save_video_prefs()

    def layout_menu(self):
        options = [("defaut", "Disposition par défaut (60 % / 40 %)", "layout"),
                   ("lecteur", "Agrandir le lecteur vidéo", "maximize"),
                   ("texte", "Agrandir la transcription", "list"),
                   ("cacher", "Afficher la transcription" if not self.side_visible else "Masquer la transcription", "panel")]

        def chosen(value):
            if value == "cacher":
                self.toggle_side()
                return
            self.toggle_side(True)
            ratio = {"defaut": self.orientation_split(None), "lecteur": 0.78, "texte": 0.36}[value]
            self.prefs["split"] = ratio
            self.prefs["split_user"] = value != "defaut"
            self.root.after(80, lambda: self.apply_split(ratio))
            self.save_video_prefs()
        ui.Dropdown(self.layout_button, options, None, chosen, title="Disposition")

    def orientation_split(self, size):
        """Part du lecteur adaptee a l'orientation : verticale 42 %, carree 50 %, horizontale 60 %."""
        size = size or self.size
        if not size:
            return DEFAULT_SPLIT
        ratio = size[0] / max(1, size[1])
        return 0.42 if ratio < 0.85 else 0.5 if ratio < 1.2 else DEFAULT_SPLIT

    # ---- preferences de GUELAGLOU Video
    def save_video_prefs(self):
        try:
            self.prefs.update({"source": self.source.get(), "target": self.target.get(), "quality": self.quality.get(),
                               "wait": bool(self.wait_var.get()), "show_source": bool(self.show_source.get()),
                               "volume": int(self.volume.get()), "speed": self.speed, "sub_size": self.sub_size,
                               "display": int(self.display.get()), "side_visible": self.side_visible})
        except Exception:
            pass
        save_video_prefs(self.prefs)

    # ---- son : volume, muet, vitesse, piste
    def volume_changed(self):
        if self.muted and self.volume.get() > 0:
            self.muted = False
            self.mute_button.set_text(icon_name="volume")
        self.apply_volume()
        self.save_video_prefs()

    def toggle_mute(self):
        self.muted = not self.muted
        self.mute_button.set_text(icon_name="mute" if self.muted else "volume")
        self.apply_volume()

    def speed_changed(self, value):
        self.speed = float(value)
        if self.audio:
            self.audio.set_speed(self.speed)
        self.save_video_prefs()
        if self.voice_on() and self.speed != 1.0:
            ui.toast(self.root, "La voix de doublage en direct reste plus juste à vitesse normale (1×).", "info", 4000)

    def track_changed(self, value):
        if not self.audio or not self.video:
            return
        position = self.audio.position()
        playing = self.audio.playing
        self.audio.close()
        self.audio = AudioPlayer(self.video, self.duration, bool(self.tracks), self.tmpdir, track=int(value), speed=self.speed)
        self.apply_volume()
        self.audio.seek(position)
        if playing:
            self.audio.play(position)
        self.update_play_button()
        ui.toast(self.root, f"Piste audio {int(value) + 1} sélectionnée.", "info")

    # ---- navigation par phrase
    def step_sentence(self, step):
        if not self.audio or not self.items:
            return
        position = self.audio.position() + self.sync_offset
        index = bisect.bisect_right(self.starts, position + 0.05) - 1
        if step < 0 and index >= 0 and position - self.items[index]["start"] > 1.5:
            target = index                                  # retour au debut de la phrase en cours
        else:
            target = max(0, min(len(self.items) - 1, index + step))
        self.seek(self.items[target]["start"] - self.sync_offset)

    # ---- transcription : recherche, copie, correction
    def focus_search(self):
        if not self.side_visible:
            self.toggle_side(True)
        self.search_entry.focus_set()
        return "break"

    def search_changed(self):
        count = self.transcript.search(self.search_var.get())
        query = self.search_var.get().strip()
        self.search_count.configure(text="" if not query else (f"1/{count}" if count else "0 résultat"))
        if count:
            self.follow_after = time.monotonic() + 8.0

    def search_step(self, step):
        if not self.transcript.matches:
            return "break"
        self.transcript.next_match(step)
        self.follow_after = time.monotonic() + 8.0
        self.search_count.configure(text=f"{self.transcript.match_index + 1}/{len(self.transcript.matches)}")
        self.follow_button.place(relx=1.0, rely=1.0, x=-ui.S(self.root, 18), y=-ui.S(self.root, 12), anchor="se")
        return "break"

    def copy_text(self, text, message="Copié dans le presse-papiers."):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        ui.toast(self.root, message)

    def copy_all(self):
        if not self.items:
            ui.toast(self.root, "La transcription est encore vide.", "info")
            return
        lines = []
        for item in self.items:
            lines.append(f"[{clock(item['start'])}] {item['translation']}")
            if self.show_source.get() and item["original"] != item["translation"]:
                lines.append(f"          {item['original']}")
        self.copy_text("\n".join(lines), f"Transcription copiée ({len(self.items)} phrases).")

    def edit_item(self, index):
        """Corriger la traduction d'une phrase (gardee dans le cache, utilisee par les exports)."""
        if not (0 <= index < len(self.items)):
            return
        item = self.items[index]
        t = theme.current()
        S = lambda px: ui.S(self.root, px)
        modal = ui.Modal(self.root, width=560, blur=False)
        tk.Label(modal.body, text="Corriger la phrase", font=ui.font("section"), bg=t["surface"], fg=t["text"],
                 anchor="w").pack(fill="x")
        tk.Label(modal.body, text=f"{clock(item['start'])} · texte d'origine :", font=ui.font("small"), bg=t["surface"],
                 fg=t["muted"], anchor="w").pack(fill="x", pady=(S(8), 0))
        tk.Label(modal.body, text=item["original"], font=ui.font("body"), bg=t["surface"], fg=t["muted"], anchor="w",
                 justify="left", wraplength=S(500)).pack(fill="x")
        tk.Label(modal.body, text="Traduction :", font=ui.font("label"), bg=t["surface"], fg=t["text"],
                 anchor="w").pack(fill="x", pady=(S(12), S(4)))
        area = tk.Text(modal.body, height=4, wrap="word", font=ui.font("body"), relief="flat", bg=t["surface2"],
                       fg=t["text"], insertbackground=t["text"], padx=S(10), pady=S(8), highlightthickness=1,
                       highlightbackground=t["border"], highlightcolor=t["accent"])
        area.insert("1.0", item["translation"])
        area.pack(fill="x")
        area.after(80, area.focus_set)
        row = tk.Frame(modal.body, bg=t["surface"])
        row.pack(fill="x", pady=(S(16), 0))

        def save():
            text = " ".join(area.get("1.0", "end").split())
            modal.close(text or None)
        ui.Button(row, "Enregistrer", "check", save, variant="primary", bg="surface").pack(side="right")
        ui.Button(row, "Annuler", None, lambda: modal.close(None), bg="surface").pack(side="right", padx=(0, S(8)))
        text = modal.show()
        if text and text != item["translation"]:
            item["translation"] = text
            item["modifie"] = True
            self.dirty = True
            try:
                import apprentissage
                apprentissage.memoire().apprendre([(item["original"], text)], self.language or "auto",
                                                  TARGETS[self.target.current()][1], "correction", self.video)
            except Exception:
                log("Apprentissage : " + traceback.format_exc())
            self.save_cache(force=True)
            self.transcript.relayout()
            self.show_subtitle(force=True)
            ui.toast(self.root, "Les sous-titres ont été mis à jour.")

    def source_toggled(self):
        self.transcript.relayout()
        self.save_video_prefs()

    # ---- ecran : zoom, cadre, zones de securite
    def zoom_changed(self):
        self.zoom_label.configure(text=f"{round(self.screen.zoom * 100)} %")
        self.fit_picture()

    def frame_menu(self):
        options = [(None, "Aucun cadre (image entière)")] + [(r, label) for r, label in FRAME_RATIOS]

        def chosen(value):
            self.screen.frame_ratio = value
            self.screen.layout()
        ui.Dropdown(self.screen_tools, options, self.screen.frame_ratio, chosen, title="Aperçu du format de sortie")

    def safe_menu(self):
        options = [(None, "Masquer les zones de sécurité")] + [(n, f"Zones de sécurité : {n}") for n in vui.SAFE_ZONES]

        def chosen(value):
            self.screen.safe_zone = value
            self.screen.layout()
        ui.Dropdown(self.screen_tools, options, self.screen.safe_zone, chosen, title="Zones de sécurité")

    # ---- voix
    def apply_volume(self):
        if not self.audio:
            return
        mode = self.voice_mode.current() if hasattr(self, "voice_mode") else 0
        level = 0.0 if getattr(self, "muted", False) else float(self.volume.get())
        self.audio.set_volume(level * VOICE_DUCK.get(mode, 1.0))

    # Reaction au choix d'une voix dans la liste.
    def voice_genre_changed(self):
        """Phase 1 : voix d'homme / de femme changee (menu ⋯ ou fenetre d'export) ; la voix en direct suit."""
        if self.voice is not None:
            self.voice.genre_changed()
            if self.voice_mode.current():
                self.voice_changed()

    def voice_genre_menu(self, anchor):
        import voix_genre

        def chosen(value):
            voix_genre.set_genre(value)
            self.voice_genre_changed()
            ui.toast(self.root, voix_genre.GENRES[value] + " pour le doublage et la lecture à voix haute.", "info")
        ui.Dropdown(anchor, list(voix_genre.GENRES.items()), voix_genre.genre(), chosen, title="Voix du doublage")

    # ---- Phase 3 (24/12/2026) : DISTINGUER LES PERSONNES QUI PARLENT (moteur-local/locuteurs.py, sherpa-onnx)
    #  - start_speakers() : a l'ouverture d'une video (et a la fin de la traduction pour une video en ligne),
    #    un fil en arriere-plan lit tout le son (16 kHz), trouve « qui parle quand » et devine le genre de chaque
    #    personne. Le resultat est garde a cote de la video : <video>.locuteurs.json (rien a refaire ensuite).
    #    Video en ligne : le fil attend d'abord que tout le son soit recu (source_lien.feed), puis calcule.
    #  - Chaque phrase recoit « locuteur » (1, 2...), « locuteur_nom » et « locuteur_genre » : la transcription
    #    affiche une pastille de couleur, le doublage donne une voix par personne (doublage.SpeakerVoices) et les
    #    exports peuvent ecrire « Nom : » (reglage « Activé + noms dans les exports »).
    #  - Clic sur la pastille : renommer la personne, corriger son genre, ou dire qu'une phrase est d'une autre personne.
    def speakers_state(self):
        try:
            import locuteurs
            if not locuteurs.installed():
                return "à installer"
            return locuteurs.REGLAGES[locuteurs.reglage()].lower()
        except Exception:
            return "à installer"

    def speakers_visible(self):
        """Pastilles affichees ? (reglage actif et personnes trouvees pour cette video)"""
        try:
            import locuteurs
            return locuteurs.reglage() != "non" and bool(self.speaker_turns)
        except Exception:
            return False

    def speaker_genre(self, index):
        """Genre de la voix pour une phrase (lecture a voix haute) : celui de la personne, sinon None."""
        if not self.speakers_visible() or not (0 <= index < len(self.items)):
            return None
        genre = self.items[index].get("locuteur_genre")
        return genre if genre in ("homme", "femme") else None

    def speakers_path(self, video=None):
        return Path(f"{video or self.video}.locuteurs.json")

    def save_speakers(self):
        """Garde les tours de parole, noms et genres a cote de la video."""
        if not self.video or not self.speaker_turns:
            return
        try:
            data = {"version": 1, "duree": round(self.duration or 0, 1), "tours": self.speaker_turns,
                    "personnes": self.speaker_info}
            self.speakers_path().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            log("Personnes (enregistrement) : " + traceback.format_exc())

    def start_speakers(self, force=False):
        """Lance la recherche des personnes (fil en arriere-plan) si le reglage le permet."""
        try:
            import locuteurs
            if not self.video or locuteurs.reglage() == "non" or not locuteurs.installed():
                return
        except Exception:
            return
        if self.speaker_job is not None and not force:
            return
        video, duration = self.video, self.duration
        if not force:
            try:                                       # deja calcule pour cette video : relu tel quel
                data = json.loads(self.speakers_path(video).read_text(encoding="utf-8"))
                if data.get("version") == 1 and abs(float(data.get("duree", 0)) - float(duration or 0)) < 2:
                    self.speaker_events.put(("tours", data, video))
                    return
            except (OSError, ValueError):
                pass
        if self.speaker_job is not None:
            self.speaker_job.set()
        stop = self.speaker_job = threading.Event()
        info = dict(self.speaker_info) if force else {}

        def work():
            import locuteurs
            log(f"Personnes qui parlent : recherche lancée ({'vidéo en ligne' if is_link(video) else 'fichier'}, "
                f"{duration / 60:.0f} min)")
            try:
                if is_link(video):
                    # Video en ligne (24/12/2026) : on attend que TOUT le son soit recu (quelques minutes, le son
                    # arrive bien plus vite que la lecture), sans attendre la fin de la traduction (avant : rien
                    # ne se passait avant la fin de la traduction de toute la video, 1 h pour une video d'1 h).
                    import source_lien
                    feed = source_lien.feed(video, "audio", 0)
                    shown = -1
                    while not feed.done:
                        if stop.is_set():
                            return
                        if feed.error and not feed.thread.is_alive():
                            raise RuntimeError(feed.error)
                        percent = int(feed.fraction * 100)
                        if percent // 10 != shown:
                            shown = percent // 10
                            self.speaker_events.put(("status", "Personnes qui parlent : réception du son de la vidéo "
                                                     f"en ligne ({percent} %)…", video))
                        time.sleep(1.0)
                self.speaker_events.put(("status", "Personnes qui parlent : lecture du son…", video))
                container = open_media(video, "audio")
                try:
                    stream = container.streams.audio[0]
                    audio = read_audio(container, stream, 0.0, duration, 16000, "mono", "flt")
                finally:
                    container.close()
                if stop.is_set():
                    return
                last = [0.0]

                def progress(fraction):
                    if fraction - last[0] >= 0.1:
                        last[0] = fraction
                        self.speaker_events.put(("status", f"Personnes qui parlent : {fraction:.0%}…", video))
                # Programme separe (24/12/2026) : sherpa-onnx et son onnxruntime.dll ne sont jamais charges dans
                # GUELAGLOU Video (conflit de DLL -> plantage sans message).
                self.speaker_events.put(("status", "Personnes qui parlent : calcul en cours…", video))
                turns, genres = locuteurs.calculer_a_part(audio, Path(self.tmpdir) / "personnes", progress, stop)
                del audio
                log(f"Personnes qui parlent : {len({t[2] for t in turns})} trouvée(s), {len(turns)} tours de parole, "
                    f"genres {genres}")
                people = {}
                for person in sorted({t[2] for t in turns}):
                    old = info.get(str(person), {})
                    people[str(person)] = {"nom": old.get("nom") or f"Personne {person}",
                                           "genre": old.get("genre_corrige") and old.get("genre") or genres.get(person),
                                           "genre_corrige": bool(old.get("genre_corrige"))}
                self.speaker_events.put(("tours", {"tours": turns, "personnes": people, "nouveau": True}, video))
            except InterruptedError:
                pass
            except Exception as error:
                log("Personnes qui parlent : " + traceback.format_exc())
                self.speaker_events.put(("erreur", str(error), video))
        threading.Thread(target=work, daemon=True, name="personnes").start()

    def handle_speakers(self, kind, data):
        """Resultat du fil « personnes » (dans l'interface)."""
        if kind == "status":
            self.status.set(data)
            return
        if kind == "erreur":
            self.speaker_job = None
            self.status.set("Personnes qui parlent : impossible pour cette vidéo (détails dans polyglot-video.log).")
            return
        self.speaker_job = None
        self.speaker_turns = [tuple(t) for t in data.get("tours", [])]
        self.speaker_info = data.get("personnes", {})
        self.mark_speakers(self.items)
        self.dirty = True
        if data.get("nouveau"):
            self.save_speakers()
            count = len(self.speaker_info)
            self.status.set(f"Personnes qui parlent : {count} trouvée{'s' if count > 1 else ''}. "
                            "Cliquez sur une pastille pour renommer une personne ou corriger son genre.")
        self.transcript.relayout()
        self.voice_cache_reset()

    def mark_speakers(self, items):
        """Met le numero, le nom et le genre de la personne sur des phrases (une correction a la main est gardee)."""
        import locuteurs
        free = [i for i in items if not i.get("locuteur_main")]
        locuteurs.assign(free, self.speaker_turns)
        for item in items:
            person = item.get("locuteur")
            if person is None:
                continue
            about = self.speaker_info.get(str(person), {})
            item["locuteur_nom"] = about.get("nom") or f"Personne {person}"
            item["locuteur_genre"] = about.get("genre")

    def voice_cache_reset(self):
        """Les voix deja preparees pour la lecture a voix haute sont refaites avec le genre de chaque personne."""
        if self.voice is not None:
            with self.voice.lock:
                self.voice.files.clear()

    def speakers_menu(self, anchor):
        import locuteurs
        if not locuteurs.installed():
            ui.message(self.root, "info", "Reconnaissance des personnes non installée",
                       "Pour savoir qui parle (une couleur et une voix par personne), double-cliquez sur "
                       "moteur-local\\INSTALLER_LOCUTEURS.cmd (sherpa-onnx Apache-2.0, pyannote MIT, WeSpeaker "
                       "CC BY 4.0 ; environ 40 Mo, Internet une fois), puis redémarrez GUELAGLOU.",
                       buttons=[("OK", "primary")])
            return
        labels = list(locuteurs.REGLAGES.items())
        if self.video and self.speaker_turns:
            labels.append(("refaire", "Refaire la recherche pour cette vidéo"))

        def chosen(value):
            if value == "refaire":
                self.start_speakers(force=True)
                return
            locuteurs.set_reglage(value, self.prefs)
            self.save_video_prefs()
            ui.toast(self.root, "Distinguer les personnes : " + locuteurs.REGLAGES[value].lower() + ".", "info")
            if value != "non":
                self.start_speakers()
            self.transcript.relayout()
            self.voice_cache_reset()
        ui.Dropdown(anchor, labels, locuteurs.reglage(), chosen, title="Distinguer les personnes")

    def edit_speaker(self, index):
        """Clic sur la pastille d'une phrase : renommer, corriger le genre, ou changer la personne de la phrase."""
        if not (0 <= index < len(self.items)) or self.items[index].get("locuteur") is None:
            return
        item = self.items[index]
        person = str(item["locuteur"])
        about = self.speaker_info.setdefault(person, {"nom": f"Personne {person}", "genre": None})
        options = [("nom", f"Renommer « {about.get('nom')} »…", "edit"),
                   ("homme", "Voix d'homme pour cette personne", "mic"),
                   ("femme", "Voix de femme pour cette personne", "mic")]
        for other, data in sorted(self.speaker_info.items(), key=lambda kv: int(kv[0])):
            if other != person:
                options.append(("p" + other, f"Cette phrase est de : {data.get('nom') or 'Personne ' + other}", None))
        options.append(("nouvelle", "Cette phrase est d'une nouvelle personne", "plus"))

        def chosen(value):
            if value == "nom":
                name = ui.ask_text(self.root, "Nom de la personne",
                                   "Ce nom remplace « Personne " + person + " » partout (transcription, exports).",
                                   about.get("nom") or "")
                if not name:
                    return
                about["nom"] = name[:40]
            elif value in ("homme", "femme"):
                about["genre"], about["genre_corrige"] = value, True
            else:
                if value == "nouvelle":
                    new = str(max(int(k) for k in self.speaker_info) + 1)
                    self.speaker_info[new] = {"nom": f"Personne {new}", "genre": about.get("genre")}
                else:
                    new = value[1:]
                item["locuteur"], item["locuteur_main"] = int(new), True     # correction a la main : gardee
            self.mark_speakers(self.items)
            self.dirty = True
            self.save_speakers()
            self.transcript.relayout()
            self.voice_cache_reset()
        # Le menu s'ouvre sous la souris : petit repere invisible place a l'endroit du clic.
        anchor = tk.Frame(self.transcript, width=1, height=1)
        anchor.place(x=max(0, self.root.winfo_pointerx() - self.transcript.winfo_rootx()),
                     y=max(0, self.root.winfo_pointery() - self.transcript.winfo_rooty()))
        self.root.update_idletasks()
        ui.Dropdown(anchor, options, None, chosen, title=about.get("nom") or f"Personne {person}")
        self.root.after(800, anchor.destroy)

    # ---- Phase 4 (26/12/2026) : DOUBLAGE AVEC LA VOIX D'ORIGINE (moteur-local/timbre_voix.py, OpenVoice V2)
    #  Le reglage est lu au moment de l'export (doublage.build_track -> TimbreKeeper) : chaque phrase doublee prend
    #  le timbre de la personne qui la dit (personnes de la Phase 3). Desactive par defaut ; l'activer affiche un
    #  rappel sur les droits et l'accord des personnes. Le fichier exporte porte une mention dans ses informations.
    def timbre_state(self):
        try:
            import timbre_voix
            if not timbre_voix.installed():
                return "à installer"
            if not timbre_voix.reglage():
                return "désactivé"
            return "OpenVoice" if timbre_voix.moteur() == "openvoice" else "activé"
        except Exception:
            return "à installer"

    def timbre_menu(self, anchor):
        import timbre_voix
        if not timbre_voix.installed():
            ui.message(self.root, "info", "Voix d'origine non installée",
                       "Pour que le doublage garde la voix des personnes de la vidéo, double-cliquez sur "
                       "moteur-local\\INSTALLER_TIMBRE_VOIX.cmd (OpenVoice V2, licence MIT, environ 35 Mo, Internet "
                       "une fois), puis redémarrez GUELAGLOU.", buttons=[("OK", "primary")])
            return
        # Phase 4 bis : « Activé » prend Chatterbox (plus naturel) quand il est installe, avec une carte NVIDIA et
        # pour ses 22 langues, sinon OpenVoice ; « OpenVoice seulement » est plus rapide.
        try:
            import chatterbox_voix
            avec_chatterbox = chatterbox_voix.installed() and chatterbox_voix.cuda()
        except Exception:
            avec_chatterbox = False
        labels = [("oui", "Activé : chaque personne garde sa voix" + (" (Chatterbox si possible)" if avec_chatterbox else "")),
                  ("openvoice", "Activé, OpenVoice seulement (plus rapide)"),
                  ("non", "Désactivé : voix de synthèse")]
        current = "non" if not timbre_voix.reglage() else ("openvoice" if timbre_voix.moteur() == "openvoice" else "oui")

        def chosen(value):
            if value in ("oui", "openvoice") and not timbre_voix.reglage():
                answer = ui.message(
                    self.root, "warning", "Reproduire la voix des personnes",
                    "À utiliser seulement pour des vidéos dont vous avez les droits, ou avec l'accord des personnes "
                    "qui parlent. Reproduire la voix de quelqu'un sans son accord peut lui nuire et être interdit. "
                    "Les fichiers exportés porteront la mention « " + timbre_voix.MENTION + " ».",
                    buttons=[("Annuler", "outline"), ("Activer", "primary")], default="Annuler")
                if answer != "Activer":
                    return
            timbre_voix.set_reglage(value != "non", self.prefs, "openvoice" if value == "openvoice" else "auto")
            self.save_video_prefs()
            message = ("Doublage avec la voix d'origine activé : il s'applique aux prochains exports avec doublage."
                       if value != "non" else "Doublage avec la voix d'origine désactivé.")
            if value != "non" and not self.speaker_turns:
                message += " Conseil : activez aussi « Distinguer les personnes » pour une voix par personne."
            ui.toast(self.root, message, "info", 6000)
        ui.Dropdown(anchor, labels, current, chosen, title="Doublage avec la voix d'origine")

    def isolate_menu(self, anchor):
        """Phase 2 : isoler la voix de la musique avant d'ecouter un chant (Demucs)."""
        import separation_voix
        if not separation_voix.installed():
            ui.message(self.root, "info", "Séparation des voix non installée",
                       "Pour isoler la voix de la musique (chants plus nets, doublage qui garde la musique), "
                       "double-cliquez sur moteur-local\\INSTALLER_SEPARATION_VOIX.cmd (Demucs de Meta, licence MIT, "
                       "environ 80 Mo, Internet une fois).", buttons=[("OK", "primary")])
            return
        labels = [("auto", "Automatique (avec une carte NVIDIA)"), ("oui", "Toujours (lent sans carte NVIDIA)"),
                  ("non", "Jamais")]

        def chosen(value):
            separation_voix.set_chant_setting(value)
            ui.toast(self.root, "Isoler la voix du chant : " + dict(labels)[value].split(" (")[0].lower()
                     + ". Valable pour la prochaine écoute (« Refaire la traduction » pour cette vidéo).", "info", 5000)
        ui.Dropdown(anchor, labels, separation_voix.chant_setting(), chosen, title="Isoler la voix du chant")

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
        genre = self.speaker_genre(index)               # Phase 3 : la voix change avec la personne
        return f"{item['start']:.2f}:{genre or ''}:{text}", text, max(1.0, following - item["start"])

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
            self.voice.prepare(key, text, target, budget, self.speaker_genre(index))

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
        self.voice.speak(key, text, TARGETS[self.target.current()][1], max(1.0, budget - max(0.0, late)),
                         self.speaker_genre(index))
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
        self.status.set("Assistant IA actif : " + state if state else
                        "Mode 100 % local (gratuit et privé). « Assistant IA » pour une traduction plus fluide.")

    # ---- Mes travaux (videos deja traduites, gardees meme apres la fermeture : mes_travaux.py)
    def language_label(self, code):
        for table in (TARGETS, SOURCES):
            for name, value in table:
                if value == code and value != "auto":
                    return name.split(" (")[0]
        return (LANG_NAMES.get(code) or str(code)).capitalize()

    def remember_work(self, opened=False):
        """Note la video en cours dans « Mes travaux » (position, langues, part traduite)."""
        if not self.video:
            return
        try:
            import mes_travaux
            source = SOURCES[self.source.current()][1]
            fields = {"lignes": len(self.items), "termine": bool(self.complete),
                      "langue": self.language or (source if source != "auto" else None),
                      "cible": TARGETS[self.target.current()][1], "source_nom": self.source.get(),
                      "qualite": self.quality.get(), "duree": round(self.duration or 0, 1)}
            if self.audio and self.duration:
                position = self.audio.position()
                fields["position"] = round(0.0 if position >= self.duration - 3 else position, 1)
            if self.duration:
                done = sum(max(0.0, b - a) for a, b in self.covered)
                fields["couvert"] = round(min(1.0, done / self.duration), 3)
            if opened:
                fields.update(ouvert=time.time(), titre=media_title(self.video), image=bool(self.size),
                              type="lien" if is_link(self.video) else "fichier")
                if is_link(self.video):
                    try:
                        import source_lien
                        info = source_lien.load(self.video)
                        fields.update(page=info.get("page"), site=info.get("site"))
                    except Exception:
                        pass
            mes_travaux.record(self.video, **fields)
        except Exception:
            log("Mes travaux : " + traceback.format_exc())

    def show_works(self, event=None):
        import mes_travaux
        self.remember_work()
        mes_travaux.WorksWindow(self, self.language_label, self.resume_work).show()
        return "break"

    def resume_work(self, work):
        """Rouvre un travail : meme video, memes langues et qualite (la traduction deja faite est rechargee telle
        quelle, sans rien refaire), puis retour a l'endroit ou l'on s'etait arrete."""
        path = Path(work["chemin"])
        if not path.is_file():
            ui.message(self.root, "warning", "Vidéo introuvable",
                       "Cette vidéo n'est plus à cet endroit. Elle a peut-être été déplacée, renommée ou effacée.",
                       details=str(path))
            return
        try:
            data = json.loads(cache_path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        target = data.get("target") or work.get("cible")
        names = [name for name, code in TARGETS if code == target]
        if names:
            self.target.set(names[0])
        quality = data.get("quality") or work.get("qualite")
        if quality in [name for name, *_ in QUALITIES]:
            self.quality.set(quality)
        source_names = [name for name, _code in SOURCES]
        language = data.get("language") or work.get("langue")
        if work.get("source_nom") in source_names:
            self.source.set(work["source_nom"])
        elif language and SOURCES[self.source.current()][1] not in ("auto", language):
            self.source.set(next((n for n, c in SOURCES if c == language), SOURCES[0][0]))
        self.update_swap()
        self.save_video_prefs()
        position = float(work.get("position") or 0)
        self._resume_cache = True
        try:
            self.open(path)
        finally:
            self._resume_cache = False
        if self.video is None or str(self.video) != str(path):
            return
        title = work.get("titre") or path.stem

        def apply(tries=0):
            if self.video and self.audio and self.duration > 0:
                if 2 < position < self.duration - 1:
                    self.seek(position)
                where = f" — reprise à {clock(position)}" if 2 < position < self.duration - 1 else ""
                ui.toast(self.root, f"Travail repris : {title}{where}.", "success", 4200)
            elif tries < 60:
                self.root.after(250, lambda: apply(tries + 1))
        self.root.after(300, apply)

    def startup_works(self):
        """Au demarrage sans video : « Mes travaux » s'ouvre s'il y a deja des videos traduites (reglable)."""
        if self.video:
            return
        try:
            import mes_travaux
        except Exception:
            return
        if not mes_travaux.settings().get("au_demarrage", True):
            return
        if mes_travaux.exists() and mes_travaux.entries():
            self.show_works()
            return
        if mes_travaux.settings().get("recherche_faite"):
            return
        # premiere fois : les traductions faites avant cette liste sont cherchees en arriere-plan
        result = {}
        thread = threading.Thread(target=lambda: result.update(added=mes_travaux.find_old_works()), daemon=True)
        thread.start()

        def wait():
            if thread.is_alive():
                self.root.after(400, wait)
            elif result.get("added") and not self.video:
                self.show_works()
        wait()

    # ---- fichiers
    def open_link(self, url=""):
        """Fenetre « Lire une vidéo à partir d'un lien » (connexion Internet necessaire)."""
        try:
            import lien_video
        except ImportError as error:
            ui.message(self.root, "error", "Module manquant", "Le module de lecture des liens est absent.", details=str(error))
            return
        if self.audio and self.audio.playing:
            self.toggle()
        lien_video.open_dialog(self, url)

    def paste_link(self, event=None):
        """Ctrl+V sur la fenetre (hors champ de texte) : si le presse-papiers contient un lien, on l'ouvre."""
        focus = self.root.focus_get()
        if isinstance(focus, (tk.Entry, tk.Text, ttk.Entry)):
            return
        try:
            text = self.root.clipboard_get().strip()
        except tk.TclError:
            return
        import lien_video
        if lien_video.looks_like_url(text):
            self.open_link(text)
            return "break"

    def choose(self):
        start = Path(self.video).parent if self.video and not is_link(self.video) else Path.home() / "Videos"
        path = filedialog.askopenfilename(title="Importer une vidéo", initialdir=str(start), filetypes=MEDIA_TYPES)
        if path:
            self.open(Path(path))

    # Arrete le son, l'image et la traduction de la video en cours.
    def stop_media(self):
        self.remember_work()                     # Mes travaux : position, avancement (avant d'arreter le son)
        self.save_cache()
        if self.transcriber:
            self.transcriber.stopped = True
        if self.decoder:
            self.decoder.stopped = True
            self.decoder.wake.set()
        if self.audio:
            self.audio.close()
        self.audio = self.decoder = self.transcriber = None
        if getattr(self, "speaker_job", None) is not None:
            self.speaker_job.set()                     # Phase 3 : calcul des personnes arrete
            self.speaker_job = None
        self.speaker_turns, self.speaker_info = [], {}
        if getattr(self, "dub_listener", None):
            self.dub_listener.stopped = True
            self.dub_listener = None
        if self.video and is_link(self.video):
            try:
                import source_lien
                if not getattr(self, "_keep_feeds", False):   # « Actualiser » : on garde ce qui est deja recu
                    source_lien.stop_feeds()         # video en ligne fermee : fichiers temporaires effaces
            except Exception:
                log("Arret de la lecture en ligne : " + traceback.format_exc())
        while not self.events.empty():
            try:
                self.events.get_nowait()
            except queue.Empty:
                break

    # Ouvre une video : lecture, cache des traductions, demarrage de la traduction.
    def open(self, path):
        if not path.is_file():
            ui.message(self.root, "warning", "Fichier introuvable",
                       "Ce fichier n'existe plus à cet endroit. Il a peut-être été déplacé ou renommé.", details=str(path))
            return
        try:
            duration, size, has_audio = probe(path)
            self.tracks = audio_tracks(path)
        except Exception as error:
            log(traceback.format_exc())
            ui.message(self.root, "error", "Cette vidéo ne peut pas être lue",
                       "Le fichier est peut-être abîmé ou dans un format non pris en charge. Essayez une autre vidéo "
                       "(MP4, MKV, MOV, WebM...).", details=f"{path}\n\n{error}")
            return
        if duration <= 0:
            ui.message(self.root, "error", "Durée inconnue", "La durée de ce fichier est introuvable : il ne peut pas être lu.",
                       details=str(path))
            return
        self.stop_media()
        self.video, self.duration, self.size = path, duration, size
        self.root.title(f"{APP_TITLE} — {path.stem + ' (en ligne)' if is_link(path) else path.name}")
        self.items, self.starts, self.covered = [], [], []
        self.language, self.complete, self.current_item = None, False, None
        self.auto_paused = False
        self.rebuild_transcript()
        self.clear_subtitle()
        self.original.configure(text="")
        self.timeline.set_duration(duration)
        self.timeline.set_position(0)
        self.position_var.set(0)
        self.reference = self.reference_mode = self.reference_kind = self.reference_choice = None
        self.site_align, self.reference_offset, self.track_offset = None, 0.0, None
        self.scout_token = None
        self.track_select.set_values([(i, label) for i, label in enumerate(self.tracks)] or [(0, "Aucune piste")], 0)
        self.track_select.set_enabled(len(self.tracks) > 1)
        self.responsive_controls(force=True)
        self.lyric_clauses = []
        self.song_version, self.song_keep = (SONG_VERSION if self.song_active(media_title(path)) else 0), 0
        try:
            if lyrics_path(path).is_file():
                self.lyric_clauses = lyric_clauses(lyrics_path(path).read_text(encoding="utf-8"))
        except Exception:
            pass
        self.load_cache()
        self.audio = AudioPlayer(path, duration, has_audio, self.tmpdir, track=0, speed=self.speed)
        self.apply_volume()
        self.audio.prepare(0)
        self.screen.set_zoom(1.0)
        if size:
            self.screen.placeholder = False
            self.screen.show_placeholder("Chargement de l'image…", "film")
            self.decoder = VideoDecoder(path)
            self.fit_picture()
            self.decoder.start()
            self.decoder.seek(0.0)
            self.need_frame = True
            if not self.prefs.get("split_user"):
                self.root.after(100, lambda: self.apply_split(self.orientation_split(size)))
        else:
            self.photo = None
            self.screen.show_placeholder(path.name, "music")
        self.start_transcriber()
        self.update_play_button()
        self.update_swap()
        self.start_scout()
        self.start_speakers()                      # Phase 3 : qui parle quand (en arriere-plan)
        self.remember_work(opened=True)

    # Demarre la reconnaissance + traduction avec les reglages choisis.
    def start_transcriber(self):
        if self.transcriber:
            self.transcriber.stopped = True
        if not self.video:
            return
        quality = QUALITIES[self.quality.current()]
        title = media_title(self.video)
        song = self.song_active(title)
        self.transcriber = Transcriber(self.video, self.duration, SOURCES[self.source.current()][1],
                                       TARGETS[self.target.current()][1], quality, self.events,
                                       covered=self.covered, language=self.language, song=song, title=title)
        if song:
            self.status.set("Mode chant : paroles de chanson (grand modèle d'écoute, vers par vers).")
        self.transcriber.playhead = self.audio.position() if self.audio else 0.0
        self.transcriber.start()
        self.draw_coverage()

    def ask_lyrics(self):
        """Traduction connue d'un chant (collee par l'utilisateur) : chaque ligne reconnue est remplacee par la ligne
        de reference qui dit la meme chose (refrains compris). Gardee a cote de la video (<video>.paroles.txt)."""
        path = lyrics_path(self.video)
        try:
            current = path.read_text(encoding="utf-8") if path.is_file() else ""
        except OSError:
            current = ""
        text = ui.ask_long_text(self.root, "Traduction connue des paroles",
                                "Collez la traduction juste du chant, un vers par ligne (dans la langue de traduction). "
                                "GUELAGLOU remplace chaque ligne traduite par le vers qui dit la même chose, partout où il "
                                "revient. Les lignes corrigées à la main ne sont pas touchées. Laissez vide pour retirer.",
                                current, ok="Appliquer")
        if text is None:
            return
        try:
            if text.strip():
                path.write_text(text.strip() + "\n", encoding="utf-8")
            elif path.is_file():
                path.unlink()
        except OSError as error:
            ui.message(self.root, "error", "Enregistrement impossible", str(error))
            return
        self.lyric_clauses = lyric_clauses(text)
        changed = 0
        for item in self.items:
            if item.get("modifie"):
                continue
            before = item["translation"]
            self.set_pieces(item, self.line_pieces(item))      # repart de la traduction d'avant les paroles
            changed += item["translation"] != before
        if not self.lyric_clauses:
            self.transcript.relayout()
            self.dirty = True
            self.save_cache(force=True)
            self.show_subtitle(force=True)
            ui.toast(self.root, "Paroles retirées : les lignes reprennent leur traduction d'origine.", "info")
            return
        self.transcript.relayout()
        self.dirty = True
        self.save_cache(force=True)
        self.show_subtitle(force=True)
        ui.toast(self.root, f"Paroles appliquées : {changed} ligne{'s' if changed > 1 else ''} remplacée"
                 f"{'s' if changed > 1 else ''}. Les suivantes le seront aussi.", "success")

    def song_active(self, title=None):
        mode = self.prefs.get("mode_chant", "auto")
        if mode in ("oui", "non"):
            return mode == "oui"
        return bool(SONG_WORDS.search(title if title is not None else media_title(self.video) if self.video else ""))

    def song_menu(self, anchor):
        labels = [("auto", "Automatique (d'après le titre)", "wand"), ("oui", "Activé : chansons, louange, clips", "music"),
                  ("non", "Désactivé : parole (cours, conférences)", "mic")]

        def chosen(value):
            if value == self.prefs.get("mode_chant", "auto"):
                return
            self.prefs["mode_chant"] = value
            self.save_video_prefs()
            ui.toast(self.root, "Mode chant : " + dict((v, l) for v, l, _i in labels)[value].split(" :")[0].split(" (")[0]
                     + ". La traduction est refaite.", "info")
            self.settings_changed()
        ui.Dropdown(anchor, labels, self.prefs.get("mode_chant", "auto"), chosen, title="Mode chant")

    def offer_song_redo(self, video):
        """Chanson traduite avec un ancien mode chant : propose de la refaire (des vers pouvaient manquer)."""
        if self.video != video:
            return
        kept = sum(1 for item in self.items if item.get("modifie"))
        extra = (f" Vos {kept} ligne{'s' if kept > 1 else ''} corrigée{'s' if kept > 1 else ''} à la main "
                 "seront aussi refaites.") if kept else ""
        choice = ui.message(self.root, "question", "Traduction faite avec un ancien mode chant",
                            "Cette chanson a été traduite avant l'amélioration du mode chant : des vers peuvent manquer "
                            "ou être restés affichés trop longtemps. Voulez-vous refaire la traduction maintenant ? "
                            "Elle reprend depuis l'endroit regardé, le reste suit en arrière-plan." + extra,
                            buttons=[("Garder l'ancienne", "secondary"), ("Refaire la traduction", "primary")])
        if self.video != video:
            return
        if choice == "Refaire la traduction":
            self.settings_changed()
            ui.toast(self.root, "La traduction de la chanson est refaite.", "info")
        elif choice == "Garder l'ancienne":
            self.song_keep = SONG_VERSION           # ne plus demander pour cette video
            self.dirty = True
            self.save_cache(force=True)

    def redo_translation(self):
        """Retraduit la video depuis le debut (apres une mise a jour de GUELAGLOU, ou une traduction ratee)."""
        if not self.video:
            return
        kept = sum(1 for item in self.items if item.get("modifie"))
        extra = (f" Vos {kept} ligne{'s' if kept > 1 else ''} corrigée{'s' if kept > 1 else ''} à la main "
                 "seront aussi refaites.") if kept else ""
        choice = ui.message(self.root, "question", "Refaire la traduction",
                            "La traduction actuelle de cette vidéo est effacée et refaite depuis le début, avec les "
                            "derniers réglages et la traduction connue des paroles." + extra,
                            buttons=[("Annuler", "secondary"), ("Refaire", "primary")])
        if choice == "Refaire":
            self.settings_changed()
            ui.toast(self.root, "La traduction est refaite.", "info")

    # Un reglage a change (langue, qualite) : on relance la traduction.
    def settings_changed(self):
        self.update_swap()
        self.save_video_prefs()
        if not self.video:
            return
        self.dirty = False                      # l'ancienne traduction est deja enregistree ; ne pas la reecrire
        self.stop_transcriber_only()
        self.song_version = SONG_VERSION if self.song_active() else 0      # traduction refaite avec le mode actuel
        self.items, self.starts, self.covered = [], [], []
        self.language, self.complete, self.current_item = None, False, None
        self.rebuild_transcript()
        self.show_subtitle(force=True)
        self.start_transcriber()
        # Les sous-titres de la video valaient pour l'ancienne langue cible : on recherche a nouveau.
        self.reference = self.reference_mode = self.reference_kind = self.reference_choice = None
        self.start_scout()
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
                or (data.get("online", "") != cloud_status() and not getattr(self, "_resume_cache", False))
                or (source != "auto" and data.get("language") != source)):
            return
        self.language = data.get("language")
        self.reference, self.reference_mode = data.get("reference"), data.get("reference_mode")
        self.reference_kind, self.reference_choice = data.get("reference_kind"), data.get("reference_choice")
        self.exports = data.get("exports", [])
        self.covered = [tuple(span) for span in data.get("covered", [])]
        for item in data.get("items", []):
            self.add_item(item, save=False)
        self.complete = bool(data.get("complete"))
        self.status.set("Traduction déjà préparée retrouvée pour cette vidéo.")
        self.song_version, self.song_keep = data.get("chant", 0), data.get("chant_garde", 0)
        if (self.items and not self.reference and self.song_active() and self.song_version < SONG_VERSION
                and self.song_keep < SONG_VERSION):
            video = self.video
            self.root.after(1500, lambda: self.offer_song_redo(video))

    # Sauvegarde les traductions (au plus toutes les quelques secondes, sauf force=True).
    def save_cache(self, force=False):
        if not self.video or not self.items or not (self.dirty or force):
            return
        target = TARGETS[self.target.current()][1]
        if any(item.get("cible") not in (None, target) for item in self.items):
            log("Cache non enregistre : phrases de plusieurs langues cibles.")
            return
        data = {"version": 3, "target": TARGETS[self.target.current()][1], "quality": QUALITIES[self.quality.current()][0],
                "online": cloud_status(), "reference": self.reference, "reference_mode": self.reference_mode,
                "reference_kind": self.reference_kind, "reference_choice": getattr(self, "reference_choice", None),
                "exports": getattr(self, "exports", []),
                "chant": getattr(self, "song_version", 0), "chant_garde": getattr(self, "song_keep", 0),
                "language": self.language, "covered": self.covered, "complete": self.complete, "items": self.items}
        try:
            cache_path(self.video).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            self.dirty = False
        except OSError:
            pass
        self.last_save = time.monotonic()
        self.remember_work()

    # Ouvre la fenetre « Apercu de la traduction » (styles, apercu, correction, MP4 incruste).
    def open_export(self):
        if not self.video or not self.items:
            ui.message(self.root, "info", "Pas encore de traduction",
                       "Importez d'abord une vidéo et attendez que quelques phrases soient traduites.")
            return
        if not self.size:
            ui.message(self.root, "info", "Fichier audio sans image",
                       "Ce fichier est un son : utilisez « Exporter ma vidéo » pour les sous-titres et la transcription.")
            return
        if not self.complete:
            choice = ui.message(self.root, "question", "Traduction pas encore terminée",
                                "Seules les phrases déjà traduites apparaîtront dans l'aperçu et dans la vidéo exportée.",
                                buttons=[("Attendre", "secondary"), ("Ouvrir quand même", "primary")])
            if choice != "Ouvrir quand même":
                return
        if self.audio and self.audio.playing:
            self.toggle()
        try:
            import fenetre_export
            position = self.audio.position() if self.audio else 0.0
            fenetre_export.ExportWindow(self.root, self, self.video, self.items, self.language,
                                        TARGETS[self.target.current()][1], self.duration, position)
        except ImportError as error:
            ui.message(self.root, "error", "Module manquant",
                       "Relancez INSTALLER_POLYGLOT_VIDEO.vbs pour installer les éléments nécessaires.", details=str(error))

    # « Exporter ma video » : centre d'exportation (lot 4) ; en attendant, sous-titres + texte.
    def export_center(self):
        try:
            import centre_export
        except ImportError:
            self.export()
            return
        if not self.video or not self.items:
            ui.message(self.root, "info", "Rien à exporter pour l'instant",
                       "Importez une vidéo et attendez que des phrases soient traduites.")
            return
        centre_export.open_center(self)

    # Exporte les sous-titres (.srt) et le texte (.txt).
    def export(self, silent=False):
        if not self.items:
            if not silent:
                ui.message(self.root, "info", "Rien à exporter pour l'instant", "Aucun sous-titre n'est encore prêt.")
            return
        try:
            outputs = export_files(self.video, self.items, self.language, TARGETS[self.target.current()][1])
            # Noms des fichiers ecrits par GUELAGLOU : ils ne seront jamais pris pour de « vrais » sous-titres.
            self.exports = sorted(set(getattr(self, "exports", []) or []) | {p.name for p in outputs})
            try:
                import sous_titres_video
                sous_titres_video.register_written(outputs)
            except Exception:
                pass
            self.dirty = True
        except OSError as error:
            log(f"Export impossible : {error}")
            if not silent:
                ui.message(self.root, "error", "Enregistrement impossible",
                           "Les fichiers n'ont pas pu être écrits à côté de la vidéo (dossier protégé ou disque plein).",
                           details=str(error))
            return
        if silent:
            return
        partial = " La traduction n'est pas encore terminée : seules les parties prêtes sont exportées." if not self.complete else ""
        choice = ui.message(self.root, "success", "Vos sous-titres sont prêts !",
                            "Enregistrés à côté de la vidéo : " + ", ".join(p.name for p in outputs) + "." + partial,
                            buttons=[("Fermer", "secondary"), ("Ouvrir le dossier", "primary")])
        if choice == "Ouvrir le dossier":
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
        self.play_button.set_text(icon_name="pause" if playing else "play")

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
        self.timeline.set_position(at)
        self.show_subtitle(force=True)

    def timeline_drag(self, dragging):
        self.dragging = dragging

    def timeline_seek(self, at):
        self.dragging = False
        self.seek(at)

    # Avance ou recule de 'delta' secondes.
    def jump(self, delta):
        if self.audio:
            self.seek(self.audio.position() + delta)

    # Clic sur une phrase du texte : la video va a cet endroit.
    def transcript_click(self, index):
        if 0 <= index < len(self.items):
            self.seek(self.items[index]["start"])

    def render_item(self, index):
        self.transcript.append(index)

    # Redessine toute la transcription (apres changement de mode ou de taille).
    def rebuild_transcript(self):
        self.transcript.active = None
        self.transcript.relayout(keep=True)
        self.current_item = -1
        self.highlight_item = -1

    # La fenetre a change de taille : on adapte l'image.
    def resized(self, event=None):
        self.fit_picture()
        width = max(300, self.screen.winfo_width() - 60)
        self.subtitle.configure(wraplength=width)
        self.original.configure(wraplength=width)

    # Calcule la taille de l'image pour remplir l'ecran sans deformer (x zoom).
    def fit_picture(self):
        if not (self.decoder and self.size):
            return
        width = max(160, self.screen.winfo_width())
        height = max(90, self.screen.winfo_height())
        vw, vh = self.size
        zoom = self.screen.zoom
        scale = min(width / vw, height / vh, 1.0 if vw >= 960 else 2.0) * zoom
        w = max(2, int(vw * scale) // 2 * 2)
        h = max(2, int(vh * scale) // 2 * 2)
        limit_w, limit_h = (1280, 720) if zoom <= 1.0 else (2560, 1440)
        if w > limit_w or h > limit_h:
            k = min(limit_w / w, limit_h / h)
            w, h = max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)
        if (w, h) != self.decoder.size:
            self.decoder.size = (w, h)
            if self.audio and not self.audio.playing:
                self.decoder.frames.clear()
                self.decoder.seek(self.audio.position())
                self.need_frame = True

    # Agrandit / reduit les sous-titres (- / +), 0 = taille d'origine.
    def font_step(self, delta):
        self.sub_size = 20 if delta == 0 else max(8, min(44, self.sub_size + delta))
        self.status.set(f"Taille des sous-titres : {self.sub_size}")
        self.show_subtitle_text(getattr(self, "_sub_text", ""))
        self.save_video_prefs()

    # Plein ecran (touche F11 ou bouton).
    def toggle_fullscreen(self, state=None):
        state = not bool(int(self.root.attributes("-fullscreen"))) if state is None else state
        self.root.attributes("-fullscreen", state)
        if state:
            self.toolbar.pack_forget()
            if self.side_visible:
                self.body.forget(self.side)
        else:
            self.toolbar.pack(fill="x", before=self.controls)
            if self.side_visible and str(self.side) not in [str(p) for p in self.body.panes()]:
                self.body.add(self.side, minsize=ui.S(self.root, 300), width=ui.S(self.root, 480))
                self.root.after(80, lambda: self.apply_split(self.prefs.get("split", DEFAULT_SPLIT)))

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
                    self.screen.set_image(self.photo)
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
            self.timeline.set_position(position)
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
            elif getattr(self, "_word_cues", None):
                self.update_words(position)          # style « quelques mots » : le mot prononce change de couleur
            return
        self.current_item = item
        mode = int(self.display.get())
        if item is None or mode == 3:
            self.clear_subtitle()
            self.original.configure(text="")
            if mode != 3:
                self.show_waiting(position)
            return
        data = self.items[item]
        main = data["original"] if mode == 2 else data["translation"]
        self.subtitle.configure(fg=SUB_COLOR)
        self.show_subtitle_text(main, data["start"], data["end"], position)
        self.original.configure(text=data["original"] if mode == 1 and data["original"] != data["translation"] else "")

    def clear_subtitle(self):
        self._sub_text = ""
        self._word_cues = None
        self.subtitle.configure(text="", image="", height=2)

    LIVE_STYLE = "Réglages de l'aperçu"

    def live_style(self):
        """Style regle dans « Aperçu de la traduction » (garde dans styles_perso.json), relu seulement s'il change."""
        try:
            import export_video as ev
            mtime = ev.CUSTOM_STYLES.stat().st_mtime
        except Exception:
            return None
        if getattr(self, "_live_style", (None, None))[0] != mtime:
            self._live_style = (mtime, ev.load_styles().get(self.LIVE_STYLE))
        return self._live_style[1]

    def update_words(self, position):
        """Style « Réseaux sociaux » : groupe de mots en cours, le mot prononce dans sa couleur (comme a l'export)."""
        import export_video as ev
        from PIL import Image, ImageTk
        cues, renderer = self._word_cues
        index = ev.cue_at(cues, position)
        if index is None:
            index = 0 if position < cues[0]["start"] else len(cues) - 1
        cue = cues[index]
        word = None
        if cue["words"]:
            word = next((i for i, (_w, a, b) in enumerate(cue["words"]) if a <= position < b),
                        0 if position < cue["start"] else len(cue["words"]) - 1)
        if (index, word) == getattr(self, "_word_shown", None):
            return
        self._word_shown = (index, word)
        patch, _x, _y = renderer.overlay(cue, word)
        layer = Image.fromarray(patch, "RGBA")
        back = Image.new("RGBA", layer.size, self.subtitle.cget("bg"))
        back.alpha_composite(layer)
        self._sub_photo = ImageTk.PhotoImage(back.convert("RGB"))
        self.subtitle.configure(image=self._sub_photo, text="", height=0)

    def styled_subtitle(self, text):
        """Sous-titre dessine avec le style de l'apercu (police, couleurs, degrade, contour, fond, majuscules),
        a la taille choisie avec - / + . Renvoie False si aucun style d'apercu n'existe."""
        style = self.live_style()
        self._word_cues = None
        if not style or not text:
            return False
        import export_video as ev
        from PIL import Image, ImageTk
        px = max(10, round(self.sub_size * self.root.winfo_fpixels("1p")))
        width = max(300, int(self.subtitle.cget("wraplength") or 900))
        height = int(width * 9 / 16)
        timing = getattr(self, "_sub_timing", None)
        if style.get("layout") == "mots" and timing:
            # quelques mots a la fois, minutes comme a l'export, mot prononce en couleur
            look = dict(style, position="bas", size=px * 100 / height)
            target = TARGETS[self.target.current()][1]
            start, end, position = timing
            cues = ev.build_cues([{"start": start, "end": end, "translation": text, "original": text}], look, width,
                                 height, target, self.language)
            if cues:
                self._word_cues = (cues, ev.SubtitleRenderer(look, width, height, target, self.language))
                self._word_shown = None
                self.update_words(position)
                return True
        look = dict(style, layout="phrase", position="bas", max_lines=6, size=px * 100 / height,
                    max_chars=max(14, int(width / (px * 0.56))))
        target = TARGETS[self.target.current()][1]
        cues = ev.build_cues([{"start": 0, "end": 10, "translation": text, "original": text}], look, width, height,
                             target, self.language)
        if not cues:
            return False
        cue = {"start": 0, "end": 10, "lines": [l for c in cues for l in c["lines"]], "original_lines": [], "words": []}
        patch, _x, _y = ev.SubtitleRenderer(look, width, height, target, self.language).overlay(cue)
        layer = Image.fromarray(patch, "RGBA")
        back = Image.new("RGBA", layer.size, self.subtitle.cget("bg"))
        back.alpha_composite(layer)
        self._sub_photo = ImageTk.PhotoImage(back.convert("RGB"))
        self.subtitle.configure(image=self._sub_photo, text="", height=0)
        return True

    def show_subtitle_text(self, text, start=None, end=None, position=None):
        """Affiche le sous-titre en entier : si la phrase est trop longue pour 2 lignes a la taille choisie,
        la police est reduite un peu pour cette phrase (jamais de ligne coupee sous l'image)."""
        if start is not None:
            self._sub_timing = (float(start), float(end), float(position))
        elif text != getattr(self, "_sub_text", None):
            self._sub_timing = None
        elif getattr(self, "_sub_timing", None) and self.audio:      # meme phrase (taille -/+, style change)
            self._sub_timing = self._sub_timing[:2] + (self.audio.position() + self.sync_offset,)
        self._sub_text = text
        try:
            if self.styled_subtitle(text):
                return
        except Exception:
            log("Sous-titre avec le style de l'aperçu : " + traceback.format_exc())
        self.subtitle.configure(image="")
        family = ui._families.get("display-bold", "Segoe UI")
        size, lines = self.sub_size, 2
        try:
            width = int(self.subtitle.cget("wraplength")) or 900
            floor = max(8, self.sub_size - 6)
            while text:
                measure = tkfont.Font(root=self.root, family=family, size=size, weight="bold").measure
                count, line = 1, ""
                for word in text.split():
                    trial = (line + " " + word).strip()
                    if line and measure(trial) > width:
                        count, line = count + 1, word
                    else:
                        line = trial
                if count <= 2 or size <= floor:
                    lines = max(2, min(count, 4))
                    break
                size -= 1
        except Exception:
            pass
        self.subtitle.configure(text=text, font=(family, size, "bold"), height=lines)

    def highlight(self, index):
        """Met en valeur la carte de la phrase en cours et fait defiler la liste (sauf si l'utilisateur lit ailleurs)."""
        self.transcript.set_active(index, follow=time.monotonic() >= self.follow_after)

    def scroll_to(self, index):
        self.transcript.scroll_to(index)

    # L'utilisateur fait defiler lui-meme : on arrete de suivre et on montre le bouton 'Suivre la lecture'.
    def manual_scroll(self, event=None):
        self.follow_after = time.monotonic() + 6.0
        self.follow_button.place(relx=1.0, rely=1.0, x=-ui.S(self.root, 18), y=-ui.S(self.root, 12), anchor="se")
        tk.Misc.tkraise(self.follow_button)   # le bouton est un Canvas : lift() y designe autre chose

    # Bouton 'Suivre la lecture' : le texte suit a nouveau la video.
    def resume_follow(self):
        self.follow_after = 0.0
        self.follow_button.place_forget()
        if self.highlight_item is not None:
            self.transcript.scroll_to(self.highlight_item)

    # Message 'traduction en cours' quand la video attend la traduction.
    def show_waiting(self, position):
        if self.auto_paused or (self.audio.playing and not self.is_covered(position) and self.transcriber and self.transcriber.is_alive()):
            self.subtitle.configure(text="… traduction en préparation …", fg=SUB_ORIGINAL, font=ui.font("card"), image="",
                                    height=2)
            self._sub_text = ""
        elif self.subtitle.cget("text").startswith("…"):
            self.subtitle.configure(text="", fg=SUB_COLOR, font=(ui._families.get("display-bold", "Segoe UI"), self.sub_size, "bold"))

    # ---- messages du traducteur
    def apply_fix(self, fix):
        """Mode chant : un vers deja affiche, mal entendu, est corrige (paroles entendues plusieurs fois)."""
        index = bisect.bisect_left(self.starts, fix["start"] - 0.01)
        if index < len(self.items) and abs(self.items[index]["start"] - fix["start"]) < 0.05:
            item = self.items[index]
            if item.get("modifie"):
                return                          # une correction faite a la main n'est jamais remplacee
            parts = self.line_pieces(item)
            # ligne faite de deux morceaux recolles : seul le morceau mal entendu est remplace (avant, la ligne
            # entiere l'etait et la suite du vers disparaissait : « high and lifted up » perdu le 17/12)
            spots = [n for n, part in enumerate(parts) if part["original"].strip() == fix["avant"].strip()]
            if not spots and len(parts) > 1:
                return
            parts[spots[0] if spots else 0] = {"original": fix["original"], "brut": fix["translation"]}
            self.set_pieces(item, parts)
            self.transcript.relayout()
            self.dirty = True
            if item is self.current_item:
                self.show_subtitle(force=True)
            log(f"Mode chant : « {fix['avant']} » corrigé en « {fix['original']} »")

    @staticmethod
    def line_pieces(item):
        """Morceaux d'une ligne (texte entendu + traduction avant les paroles connues)."""
        return [dict(part) for part in item.get("morceaux") or
                [{"original": item["original"], "brut": item.get("brut", item["translation"])}]]

    def set_pieces(self, item, parts):
        """Refait une ligne a partir de ses morceaux. Avec des paroles connues, la phrase entiere leur est comparee
        (sinon « tres eleve » deja remplace + « haut et leve » du morceau suivant donnaient le vers deux fois)."""
        def glue(texts):
            return " ".join(text.strip() for text in texts if text.strip())
        item["original"] = glue(part["original"] for part in parts)
        # morceau suivi de la suite du meme vers (« … sur un trône. » + « haut et élevé. ») : pas de point entre eux
        bruts = [part["brut"].rstrip().rstrip(".") if n + 1 < len(parts) and parts[n + 1]["original"].lstrip()[:1].islower()
                 else part["brut"] for n, part in enumerate(parts)]
        item["brut"] = glue(bruts)
        item["translation"] = (apply_lyrics(item["brut"], self.lyric_clauses) if getattr(self, "lyric_clauses", None)
                               else item["brut"])
        if len(parts) > 1:
            item["morceaux"] = parts
        else:
            item.pop("morceaux", None)

    def join_cut_sentence(self, item, index):
        """Phrase coupee en deux par deux passages de traduction differents (la traduction a rattrape la lecture) :
        les deux morceaux sont reunis en une seule ligne (sous-titres et voix sans cassure). Vrai si reunie."""
        def finished(text):
            return text.rstrip().endswith((".", "!", "?", "…", "。", "？", "！", "»", '"'))

        def glue(a, b):
            return (a.rstrip() + " " + b.lstrip()).strip()

        if index < len(self.items):
            following = self.items[index]
            if (0 <= following["start"] - item["end"] <= 0.35 and not finished(item["original"])
                    and not following.get("modifie") and following["end"] - item["start"] <= 16):
                self.set_pieces(following, self.line_pieces(item) + self.line_pieces(following))
                following["start"] = item["start"]
                self.starts[index] = item["start"]
                self.transcript.relayout()
                self.dirty = True
                return True
        if index > 0:
            previous = self.items[index - 1]
            if (0 <= item["start"] - previous["end"] <= 0.35 and not finished(previous["original"])
                    and not previous.get("modifie") and item["end"] - previous["start"] <= 16):
                self.set_pieces(previous, self.line_pieces(previous) + self.line_pieces(item))
                previous["end"] = item["end"]
                self.transcript.relayout()
                self.dirty = True
                return True
        return False

    def add_item(self, item, save=True):
        # Une phrase traduite vers une autre langue (ancien reglage) n'est jamais melangee aux nouvelles.
        target = TARGETS[self.target.current()][1]
        if item.get("cible") and item["cible"] != target:
            return
        if getattr(self, "lyric_clauses", None) and not item.get("modifie"):
            item.setdefault("brut", item["translation"])       # traduction avant les paroles connues (recollage)
            item["translation"] = apply_lyrics(item["brut"], self.lyric_clauses)   # paroles connues du chant
        index = bisect.bisect_left(self.starts, item["start"])
        if index < len(self.starts) and abs(self.starts[index] - item["start"]) < 0.01:
            return
        if save and not self.reference and self.join_cut_sentence(item, index):
            return
        if save and self.reference and self.reference_mode == "traduction":
            self.apply_reference_to(item)          # recalcule aussi les phrases voisines (un sous-titre = une phrase)
        if self.speaker_turns:
            self.mark_speakers([item])                 # Phase 3 : personne qui dit cette phrase
        self.starts.insert(index, item["start"])
        self.items.insert(index, item)
        if index == len(self.items) - 1:
            self.render_item(index)
        else:
            self.transcript.relayout()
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
        try:
            for _ in range(20):
                kind, data, token = self.ui_events.get_nowait()
                if token is self.scout_token and self.video:
                    self.handle_reference(kind, data)
        except queue.Empty:
            pass
        try:
            for _ in range(10):
                kind, data, video = self.speaker_events.get_nowait()
                if video == self.video:
                    self.handle_speakers(kind, data)
        except queue.Empty:
            pass
        if len(self.items) != self._segments_count:
            self._segments_count = len(self.items)
            self.timeline.set_segments([(i["start"], i["end"]) for i in self.items])
        self.root.after(150, self.poll)

    # Traite un evenement (ligne, progression, langue detectee, erreur).
    def handle(self, kind, data):
        if kind == "status":
            self.status.set(data)
        elif kind == "ready":
            language = LANG_NAMES.get(self.language, self.language or "?")
            hint = " Si c'est faux, choisissez la bonne « Langue source »." if SOURCES[self.source.current()][1] == "auto" else ""
            self.status.set(f"Prêt — langue de la vidéo : {language}.{hint} Lancez la lecture : la traduction avance devant la vidéo.")
        elif kind == "language":
            self.language = data
            self.draw_coverage()
            if SOURCES[self.source.current()][1] == "auto":
                self.status.set(f"Langue détectée : {LANG_NAMES.get(data, data)}. Si c'est faux, choisissez la bonne « Langue source ».")
            else:
                self.status.set(f"Langue de la vidéo : {LANG_NAMES.get(data, data)}.")
        elif kind == "item":
            self.add_item(data)
        elif kind == "fix":
            self.apply_fix(data)
        elif kind == "covered":
            self.covered = data
            self.draw_coverage()
        elif kind == "complete":
            self.complete = True
            if not self.speaker_turns:
                self.start_speakers()                  # au cas ou la recherche n'aurait pas pu demarrer (Phase 3)
            self.draw_coverage()
            self.save_cache(force=True)
            if self.items:
                self.export(silent=True)
                self.status.set(f"Traduction terminée : {len(self.items)} phrases. Sous-titres enregistrés à côté de la vidéo.")
                ui.toast(self.root, f"Votre transcription est prête ({len(self.items)} phrases).")
            else:
                self.status.set("Traduction terminée : aucune parole reconnue dans ce fichier.")
        elif kind == "error":
            self.status.set("Erreur : " + data)
            self.auto_paused = False
            self.update_play_button()
            ui.message(self.root, "error", "La traduction s'est arrêtée", friendly_error(data), details=data)

    # Frise : parties deja traduites ; texte de progression sous la transcription.
    def draw_coverage(self):
        self.timeline.set_covered(self.covered)
        ready = sum(b - a for a, b in self.covered)
        percent = 100 if self.complete else min(100, ready / self.duration * 100) if self.duration else 0
        text = "Traduction de toute la vidéo terminée." if self.complete else f"Traduction préparée : {percent:.0f} % de la vidéo."
        if self.language:
            text = f"Langue de la vidéo : {LANG_NAMES.get(self.language, self.language)} · " + text
        if not self.complete and self.audio:
            position = self.audio.position()
            for a, b in self.covered:
                if a <= position < b:
                    text += f" Prête jusqu'à {clock(b)}."
                    break
        if not self.video:
            text = ""
        self.progress_label.configure(text=text)

    # Bouton « Actualiser » (F5) : tout est recharge dans la meme fenetre, sans quitter le logiciel
    # (video, traduction en cours, voix, sous-titres, barre d'outils, vocabulaire appris).
    def refresh_app(self):
        if getattr(self, "_refreshing", False):
            return
        self._refreshing = True
        try:
            position = self.audio.position() if (self.video and self.audio) else 0.0
            playing = bool(self.video and self.audio and self.audio.playing)
            try:
                if self.dirty:
                    self.save_cache()
            except Exception:
                log("Actualiser : " + traceback.format_exc())
            self.prefs = load_video_prefs()
            self.responsive_toolbar(force=True)
            if self.video:
                video = self.video
                self.status.set("Actualisation…")
                self.root.update_idletasks()
                self._keep_feeds = is_link(video)
                try:
                    self.open(video)                      # arrete et relance lecture, traduction et voix
                finally:
                    self._keep_feeds = False

                def resume(tries=0):
                    if self.video and self.audio and self.duration > 0:
                        self.seek(position)
                        if playing and not self.audio.playing:
                            self.root.after(500, self.toggle)
                        self.status.set("")
                        ui.toast(self.root, "Actualisé.", "success")
                    elif tries < 60:
                        self.root.after(250, lambda: resume(tries + 1))
                resume()
            else:
                self.rebuild_transcript()
                ui.toast(self.root, "Actualisé.", "success")
        except Exception:
            log("Actualiser : " + traceback.format_exc())
            ui.toast(self.root, "L'actualisation n'a pas abouti. Essayez « Redémarrer GUELAGLOU » (Ctrl+F5).", "info")
        finally:
            self._refreshing = False

    # Redemarrage complet (Ctrl+F5 ou menu « ⋯ ») : utile apres une mise a jour du logiciel.
    # Sauvegarde, ferme et relance GUELAGLOU Video, puis rouvre la video au meme endroit.
    def restart_app(self):
        if getattr(self, "_refreshing", False):
            return
        self._refreshing = True
        state = None
        if self.video and self.audio:
            state = {"path": str(self.video), "position": round(self.audio.position(), 2),
                     "playing": bool(self.audio.playing), "time": time.time()}
        try:
            if self.dirty:
                self.save_cache()
        except Exception:
            log("Actualiser : " + traceback.format_exc())
        try:
            if state:
                REFRESH_STATE.write_text(json.dumps(state), encoding="utf-8")
            elif REFRESH_STATE.exists():
                REFRESH_STATE.unlink()
        except Exception:
            pass
        self.status.set("Actualisation de GUELAGLOU…")
        self.root.update_idletasks()
        python = Path(sys.executable)
        if python.name.lower() == "python.exe" and (python.parent / "pythonw.exe").exists():
            python = python.parent / "pythonw.exe"           # pas de fenetre noire
        command = [str(python), str(Path(__file__).resolve())] + ([state["path"]] if state else [])
        self._relaunch = command                     # si la fermeture bloque, le garde-fou relance lui-meme
        self.close()
        self._relaunch = None                        # fermeture normale : la relance se fait ici
        try:
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(command, cwd=str(Path(__file__).resolve().parent), creationflags=flags, close_fds=True)
        except Exception:
            log("Relance impossible : " + traceback.format_exc())

    # Au demarrage apres « Actualiser » : revient a la position de lecture (et relance la lecture si elle tournait).
    def resume_after_refresh(self, initial):
        try:
            state = json.loads(REFRESH_STATE.read_text(encoding="utf-8"))
            REFRESH_STATE.unlink()
        except Exception:
            return
        if state.get("path") != str(Path(initial)) or time.time() - state.get("time", 0) > 120:
            return

        def apply(tries=0):
            if self.video and self.audio and self.duration > 0:
                self.seek(float(state.get("position", 0)))
                if state.get("playing") and not self.audio.playing:
                    self.root.after(600, self.toggle)
                ui.toast(self.root, "GUELAGLOU a été actualisé.", "success")
            elif tries < 60:
                self.root.after(250, lambda: apply(tries + 1))
        apply()

    # Ferme proprement (arrete les fils, sauvegarde, supprime les fichiers temporaires).
    # Fermeture (croix de la fenetre, Alt+F4). Revue le 24/12/2026 : elle ne peut plus rester bloquee.
    #  1. Un garde-fou arrete le logiciel si la fermeture dure plus de CLOSE_TIMEOUT secondes.
    #  2. La fenetre disparait tout de suite (l'utilisateur voit que son clic a marche).
    #  3. Chaque etape est protegee : une erreur est notee dans polyglot-video.log et les etapes
    #     suivantes ont lieu quand meme (avant : une seule erreur laissait la fenetre ouverte).
    #  4. Un deuxieme clic sur la croix pendant la fermeture arrete le logiciel immediatement.
    #  5. main() arrete ensuite le processus, meme si une traduction ou un doublage tourne encore.
    #  Limite : si le logiciel est deja fige (« Ne répond pas »), Windows ne transmet plus le clic :
    #  il faut alors le Gestionnaire des taches (Ctrl+Maj+Echap -> Fin de tache).
    def close(self):
        if getattr(self, "_closing", False):
            log("Fermeture : deuxième demande, arrêt immédiat")
            os._exit(0)
        self._closing = True
        log("Fermeture demandée")

        def guard():
            time.sleep(CLOSE_TIMEOUT)
            log(f"Fermeture bloquée plus de {CLOSE_TIMEOUT} s : arrêt forcé")
            relaunch = getattr(self, "_relaunch", None)  # « Actualiser » : relancer quand meme GUELAGLOU
            if relaunch:
                try:
                    subprocess.Popen(relaunch, cwd=str(Path(__file__).resolve().parent), close_fds=True,
                                     creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
                except Exception:
                    log("Relance impossible : " + traceback.format_exc())
            os._exit(0)
        threading.Thread(target=guard, daemon=True, name="garde-fermeture").start()
        try:
            self.root.withdraw()                     # la fenetre disparait tout de suite
            self.root.update_idletasks()
        except Exception:
            pass
        decoder = self.decoder

        def close_voice():
            if self.voice:
                self.voice.close()

        def wait_decoder():
            if decoder is not None:
                decoder.join(timeout=2)              # libere le fichier (temporaire si la video etait en ligne)

        def clean_links():
            import source_lien
            source_lien.cleanup_temp()               # copies faites pour exporter une video en ligne
        steps = [("disposition", self.remember_split),
                 ("réglages", self.save_video_prefs),
                 ("voix", close_voice),
                 ("lecture", self.stop_media),       # garde aussi « Mes travaux » et la traduction deja faite
                 ("décodeur", wait_decoder),
                 ("son Windows", lambda: mci("close all")),
                 ("fichiers temporaires", lambda: shutil.rmtree(self.tmpdir, ignore_errors=True)),
                 ("vidéos en ligne", clean_links)]
        for name, step in steps:
            try:
                step()
            except Exception:
                log(f"Fermeture ({name}) : " + traceback.format_exc())
        log("Fermeture terminée")
        try:
            self.root.destroy()
        except Exception:
            log("Fermeture (fenêtre) : " + traceback.format_exc())


# Point d'entree : Polyglot Video.exe lance ce fichier (eventuellement avec une video en argument).
def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GUELAGLOU.Video")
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
    # Fenetre fermee : on arrete aussi les traitements encore en cours (traduction, doublage, telechargement),
    # sinon le logiciel resterait ouvert en arriere-plan, invisible, et garderait la memoire (24/12/2026).
    try:
        _log_file.flush()
    except Exception:
        pass
    os._exit(0)


if __name__ == "__main__":
    main()
