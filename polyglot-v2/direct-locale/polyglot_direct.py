# GUIDE -- GUELAGLOU Direct (anciennement Polyglot Direct, Phase 6) : traduction EN DIRECT des reunions et des directs, hors ligne.
#  - Capture     : son du PC (capture « loopback » de Windows, WASAPI) et/ou micro, avec soundcard.
#  - Listener    : decoupe la parole avec la detection de voix Silero (incluse dans faster-whisper),
#                  transcrit avec Whisper (carte NVIDIA si possible, gpu.py), traduit avec le moteur Polyglot.
#                  Reglages de delai : SILENCE_END (fin de phrase), MAX_SEGMENT (phrase coupee si trop longue).
#  - Overlay     : fenetre flottante transparente, toujours au premier plan, deplacable (poignee ⠿)
#                  et redimensionnable (coin ◢). Memes styles que la video traduite (export_video.py).
#  - App         : fenetre de commande (source, langues, qualite, style, Demarrer / Pause / Arreter,
#                  transcription), enregistrement final en .txt et .docx avec l'heure de chaque phrase.
# Licences : soundcard (BSD-3), faster-whisper (MIT), Silero VAD (MIT), python-docx (MIT), Pillow (MIT-CMU).
"""GUELAGLOU Direct : sous-titres traduits en direct au-dessus de n'importe quelle application."""
import ctypes
import datetime
import os
import queue
import sys
import threading
import time
import traceback
import warnings
from pathlib import Path

import numpy as np

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
ENGINE = ROOT / "moteur-local"
VIDEO = ROOT / "video-locale"
LOG = ROOT / "polyglot-direct.log"
for folder in (ENGINE, VIDEO):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
os.chdir(ENGINE)
os.environ.setdefault("POLYGLOT_TRANSLATION_BACKEND", "light")
warnings.filterwarnings("ignore")

import tkinter as tk  # noqa: E402
from tkinter import messagebox, ttk  # noqa: E402

RATE = 16000            # frequence attendue par Whisper
SILENCE_END = 0.55      # secondes de silence qui terminent une phrase
MAX_SEGMENT = 7.0       # une phrase plus longue est envoyee quand meme (delai maximal)
KEY = "#010101"         # couleur rendue transparente dans la fenetre flottante
QUALITIES = [("Rapide (base)", "base"), ("Équilibrée (small)", "small"),
             ("Excellente (large-v3-turbo, carte NVIDIA)", "large-v3-turbo")]
SOURCES = [("Son du PC (Zoom, Teams, Meet, YouTube, TikTok Live…)", "pc"), ("Microphone", "micro"),
           ("Son du PC + microphone", "both")]


def log(message):
    try:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%H:%M:%S ") + message + "\n")
    except OSError:
        pass



# ---------------------------------------------------------------- liste de langues avec recherche (18/12/2026)

class LanguageBox(ttk.Combobox):
    """Liste deroulante de langues ou l'on peut TAPER pour chercher (« fra », « swa », « arabe »...).
    table = [(nom, code)]. Taper filtre la liste (la fleche l'ouvre) ; Entree ou la sortie du champ
    choisit la premiere langue trouvee ; un texte qui ne correspond a rien remet la langue d'avant.
    .code() renvoie le code de la langue choisie (on ne se sert plus de .current(), qui change quand
    la liste est filtree)."""

    def __init__(self, master, table, **kw):
        self.table = list(table)
        self.names = [name for name, _code in self.table]
        super().__init__(master, values=self.names, **kw)
        self.chosen = self.names[0]
        self.set(self.chosen)
        self.bind("<KeyRelease>", self._filter)
        self.bind("<<ComboboxSelected>>", self._picked)
        self.bind("<Return>", lambda e: self._confirm(reset=True))
        # La sortie du champ arrive aussi quand la liste s'ouvre : on garde alors la liste filtree.
        self.bind("<FocusOut>", lambda e: self._confirm(reset=False))

    @staticmethod
    def _plain(text):
        import unicodedata
        return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")

    def _matches(self):
        words = self._plain(self.get()).split()
        found = [n for n in self.names if all(word in self._plain(n) for word in words)]
        # les noms qui commencent par le texte tape d'abord (« an » : Anglais avant Français)
        return sorted(found, key=lambda n: not (words and self._plain(n).startswith(words[0])))

    def _filter(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        self.configure(values=self._matches() or self.names)

    def _picked(self, _event=None):
        self.chosen = self.get()
        self.configure(values=self.names)

    def _confirm(self, reset=True):
        if str(self.cget("state")) == "disabled":
            return
        if self.get() not in self.names:
            found = self._matches()
            self.set(found[0] if found and self.get().strip() else self.chosen)
        self.chosen = self.get()
        if reset:
            self.configure(values=self.names)

    def code(self):
        return dict(self.table)[self.chosen]


# ---------------------------------------------------------------- capture du son

class AudioService(threading.Thread):
    """Fil audio unique et permanent : soundcard initialise Windows (COM) dans le fil qui l'importe,
    donc toutes les captures passent par ce meme fil. Une capture = (source, sortie, evenement stop)."""
    _instance = None

    def __init__(self):
        super().__init__(daemon=True)
        self.jobs = queue.Queue()

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
            cls._instance.start()
        return cls._instance

    def run(self):
        while True:
            source, output, stop = self.jobs.get()
            try:
                self.capture(source, output, stop)
            except Exception as error:
                log("Capture : " + traceback.format_exc())
                output.put(("error", f"Capture du son impossible : {error}"))

    def capture(self, source, output, stop):
        import soundcard as sc
        devices = []
        if source in ("pc", "both"):
            devices.append(sc.get_microphone(id=str(sc.default_speaker().name), include_loopback=True))
        if source in ("micro", "both"):
            devices.append(sc.default_microphone())
        recorders = [device.recorder(samplerate=48000, channels=1, blocksize=1024) for device in devices]
        for recorder in recorders:
            recorder.__enter__()
        try:
            while not stop.is_set():
                mixed = None
                for recorder in recorders:
                    data = recorder.record(numframes=4800)       # 0,1 s a 48 kHz
                    mono = data.mean(axis=1) if data.ndim == 2 else data
                    mixed = mono if mixed is None else mixed[:len(mono)] + mono[:len(mixed)]
                usable = len(mixed) - len(mixed) % 3
                # 48 kHz -> 16 kHz : moyenne de 3 echantillons (filtre simple suffisant pour la voix).
                output.put((time.time(), mixed[:usable].reshape(-1, 3).mean(axis=1).astype(np.float32)))
        finally:
            for recorder in recorders:
                recorder.__exit__(None, None, None)


class Capture:
    """Demande une capture au fil audio (son du PC et/ou micro, mono 16 kHz, blocs de 0,1 s)."""

    def __init__(self, source, output, stop):
        self.source, self.output, self.stop = source, output, stop

    def start(self):
        AudioService.get().jobs.put((self.source, self.output, self.stop))

    def join(self, timeout=None):
        time.sleep(min(timeout or 0, 0.3))


# ---------------------------------------------------------------- reconnaissance + traduction

class _Finished(Exception):
    """Fin normale de l'ecoute (erreur de capture deja signalee)."""


class Listener(threading.Thread):
    """Decoupe la parole, transcrit, traduit ; envoie ("phrase", dict) / ("status", texte) a l'interface."""

    def __init__(self, audio, events, stop, paused, settings):
        super().__init__(daemon=True)
        self.audio, self.events, self.stop, self.paused = audio, events, stop, paused
        self.settings = settings
        self.language = None if settings["source_language"] == "auto" else settings["source_language"]
        self.previous = ""
        self.latencies = []
        self.slow = 0

    def emit(self, kind, data):
        self.events.put((kind, data))

    def load(self):
        import gpu
        from engine import LocalEngine
        try:
            from offline_guard import enable
            enable()                                   # 100 % hors ligne (sauf IA en ligne activee)
        except Exception:
            pass
        name = self.settings["model"]
        if not gpu.installed(name):
            self.emit("status", f"Modèle « {name} » absent : modèle « base » utilisé. Lancez INSTALLER_POLYGLOT_DIRECT.vbs.")
            name = "base"
        self.emit("status", f"Chargement de Whisper « {name} »…")
        self.model, self.device = gpu.load_whisper(name)
        self.emit("device", f"Whisper {name} sur {self.device}")
        self.emit("status", "Chargement du traducteur…")
        self.engine = LocalEngine()
        self.engine.require_languages(self.language or "en", self.settings["target"])

    def run(self):
        try:
            self.load()
        except Exception as error:
            log("Chargement : " + traceback.format_exc())
            self.emit("error", f"Démarrage impossible : {error}")
            return
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        vad = VadOptions(min_silence_duration_ms=int(SILENCE_END * 1000), speech_pad_ms=150)
        buffer = np.zeros(0, np.float32)
        buffer_time = None                              # heure reelle du debut du tampon
        last_check = 0.0
        self.emit("status", "À l'écoute…")
        while not self.stop.is_set():
            try:
                buffer, buffer_time, last_check = self.step(buffer, buffer_time, last_check, vad, get_speech_timestamps)
            except _Finished:
                return
            except Exception as error:
                log("Ecoute : " + traceback.format_exc())
                self.emit("status", f"Incident d'écoute ({error}) : reprise.")
                buffer, buffer_time, last_check = np.zeros(0, np.float32), None, 0.0
        self.emit("status", "Arrêté.")

    def step(self, buffer, buffer_time, last_check, vad, get_speech_timestamps):
        """Un bloc de son : ajoute au tampon, detecte la fin d'une phrase, l'envoie a handle()."""
        if True:
            try:
                stamp, chunk = self.audio.get(timeout=0.3)
            except queue.Empty:
                return buffer, buffer_time, last_check
            if stamp == "error":
                self.emit("error", chunk)
                raise _Finished()
            if self.paused.is_set():
                return np.zeros(0, np.float32), None, 0.0
            if buffer_time is None:
                buffer_time = stamp - len(chunk) / RATE
            buffer = np.concatenate([buffer, chunk])
            if len(buffer) / RATE - last_check < 0.3:
                return buffer, buffer_time, last_check
            last_check = len(buffer) / RATE
            speech = get_speech_timestamps(buffer, vad)
            duration = len(buffer) / RATE
            if not speech:
                if duration > 3:                         # rien d'utile : on garde seulement la fin
                    keep = int(0.5 * RATE)
                    buffer_time += (len(buffer) - keep) / RATE
                    buffer, last_check = buffer[-keep:], 0.0
                return buffer, buffer_time, last_check
            first, last = speech[0]["start"], speech[-1]["end"]
            silence_after = duration - last / RATE
            span = (last - first) / RATE
            if silence_after < SILENCE_END and span < MAX_SEGMENT:
                return buffer, buffer_time, last_check
            cut = last
            if silence_after < SILENCE_END:              # phrase trop longue : coupe au plus grand silence
                gaps = [(speech[i + 1]["start"] - speech[i]["end"], speech[i]["end"]) for i in range(len(speech) - 1)]
                cut = max(gaps)[1] if gaps else last
            start = max(0, first - int(0.15 * RATE))
            segment = buffer[start:min(len(buffer), cut + int(0.15 * RATE))]
            spoken_end = buffer_time + cut / RATE
            buffer_time += cut / RATE
            buffer, last_check = buffer[cut:], 0.0
            self.handle(segment, spoken_end)
            return buffer, buffer_time, last_check

    def handle(self, segment, spoken_end):
        from anti_repetition import collapse_repetitions, noise_text
        began = time.time()
        try:
            # mots appris par GUELAGLOU (videos, sites) : aident Whisper a reconnaitre noms propres et mots rares
            words = self.engine.learned_vocabulary(self.language) if self.language and self.engine else ""
            try:
                segments, info = self.model.transcribe(
                    segment, language=self.language, beam_size=1 if self.device == "processeur" else 3,
                    vad_filter=False, condition_on_previous_text=False, without_timestamps=True,
                    initial_prompt=self.previous[-200:] or None, hotwords=words or None)
            except TypeError:                                  # ancienne version de faster-whisper sans « hotwords »
                segments, info = self.model.transcribe(
                    segment, language=self.language, beam_size=1 if self.device == "processeur" else 3,
                    vad_filter=False, condition_on_previous_text=False, without_timestamps=True,
                    initial_prompt=self.previous[-200:] or None)
            text = " ".join(s.text.strip() for s in segments).strip()
        except Exception as error:
            log("Whisper : " + traceback.format_exc())
            self.emit("status", f"Reconnaissance : {error}")
            return
        language = self.language or info.language
        if self.language is None:
            # Mode automatique : la langue est verrouillee apres 2 detections sures et identiques
            # (Whisper se trompe parfois sur une phrase isolee et la "traduit" au lieu de la transcrire).
            if info.language_probability < 0.6 and getattr(self, "last_language", None):
                language = self.last_language
            if info.language_probability >= 0.7 and info.language == getattr(self, "last_language", None):
                self.confident = getattr(self, "confident", 0) + 1
                if self.confident >= 1:
                    self.language = info.language
                    self.emit("status", f"Langue parlée reconnue : {info.language} (verrouillée).")
            self.last_language = language
        if text:
            text, _looped = collapse_repetitions(text)
        if not text or noise_text(text):
            return
        self.previous = text
        target = self.settings["target"]
        try:
            # Traduction phrase par phrase (Phase 1) : NLLB ne saute plus de phrase.
            translation = text if language == target else self.engine.translate_passage(text, language, target) or text
        except Exception as error:
            translation = text
            self.emit("status", f"Traduction {language}→{target} impossible : {error}")
        now = time.time()
        latency = now - spoken_end
        work = now - began
        self.latencies = (self.latencies + [latency])[-12:]
        if work > 0.8 * (len(segment) / RATE):
            self.slow += 1
        else:
            self.slow = max(0, self.slow - 1)
        self.emit("phrase", {"time": datetime.datetime.now().strftime("%H:%M:%S"), "original": text,
                             "translation": translation, "language": language, "latency": latency,
                             "average": sum(self.latencies) / len(self.latencies), "slow": self.slow >= 3})


# ---------------------------------------------------------------- fenetre flottante

class Overlay:
    """Sous-titres flottants : fond transparent, toujours au premier plan. Poignee ⠿ pour deplacer,
    coin ◢ pour redimensionner. Les clics sur les zones transparentes passent a l'application dessous."""

    def __init__(self, root):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=KEY)
        try:
            self.win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            self.win.attributes("-alpha", 0.85)
        screen_w, screen_h = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.width, self.height = int(screen_w * 0.62), max(150, int(screen_h * 0.2))
        self.win.geometry(f"{self.width}x{self.height}+{(screen_w - self.width) // 2}+{screen_h - self.height - 70}")
        self.canvas = tk.Canvas(self.win, bg=KEY, highlightthickness=0, width=self.width, height=self.height)
        self.canvas.pack(fill="both", expand=True)
        self.photo = None
        self.cue = None
        self.style, self.target, self.language, self.bilingual = None, "fr", None, False
        self.mode = None
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "mode", None))
        self.clear_job = None
        self.draw()

    def configure(self, style, target, language, bilingual):
        self.style, self.target, self.language, self.bilingual = style, target, language, bilingual
        self.draw()

    def show(self, original, translation):
        import export_video as ev
        style = self.overlay_style()
        # Caracteres par ligne d'apres la largeur de la fenetre et la taille du texte.
        font_px = style["size"] / 100 * self.height
        max_chars = max(14, int(self.width * 0.9 / (font_px * 0.56)))
        lines = ev.wrap(translation, max_chars, self.target in ev.NO_SPACE_LANGUAGES)[-3:]
        original_lines = ev.wrap(original, int(max_chars * 1.3), self.language in ev.NO_SPACE_LANGUAGES)[-2:] \
            if self.bilingual and original != translation else []
        self.cue = {"start": 0, "end": 1, "lines": ev.balance(lines, max_chars), "original_lines": original_lines, "words": []}
        self.draw()
        if self.clear_job:
            self.win.after_cancel(self.clear_job)
        # Le sous-titre s'efface apres un moment sans nouvelle phrase.
        self.clear_job = self.win.after(int(4000 + 60 * len(translation)), self.clear)

    def clear(self):
        self.cue = None
        self.draw()

    def draw(self):
        from PIL import ImageTk
        self.width, self.height = max(200, self.win.winfo_width()), max(80, self.win.winfo_height())
        if self.width <= 200 and self.height <= 80:
            self.width, self.height = int(self.canvas["width"]), int(self.canvas["height"])
        self.photo = ImageTk.PhotoImage(self.render())
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")

    def overlay_style(self):
        """Style adapte a la fenetre flottante : texte a la taille de la fenetre, centre ; l'ombre douce
        devient un contour (sur fond transparent, une ombre floue s'afficherait comme un bloc noir)."""
        import export_video as ev
        style = dict(ev.full_style(self.style))
        style["size"] = min(28.0, style["size"] * 3.2)
        style["position"] = "milieu"
        if style["shadow"] and not style["outline"] and not style["background"]:
            style["outline"], style["shadow"] = 7, 0
        style["shadow"] = 0
        return style

    def render(self):
        """Image (PIL) de la fenetre flottante : fond KEY (transparent), sous-titre, poignee et coin."""
        from PIL import Image, ImageDraw
        import export_video as ev
        frame = np.zeros((self.height, self.width, 3), np.uint8)
        frame[:] = (1, 1, 1)
        if self.cue and self.style:
            renderer = ev.SubtitleRenderer(self.overlay_style(), self.width, self.height, self.target, self.language)
            renderer.compose(frame, self.cue, 0.5)
        image = Image.fromarray(frame)
        draw = ImageDraw.Draw(image)
        # Poignee (deplacer) et coin (redimensionner) : petites zones opaques, toujours cliquables.
        draw.rounded_rectangle([4, 4, 30, 24], radius=6, fill=(40, 40, 48))
        for dx in (11, 17, 23):                      # poignee : 2 rangees de 3 points
            for dy in (10, 17):
                draw.ellipse([dx - 1.5, dy - 1.5, dx + 1.5, dy + 1.5], fill=(200, 200, 210))
        draw.polygon([(self.width - 2, self.height - 18), (self.width - 2, self.height - 2), (self.width - 18, self.height - 2)],
                     fill=(90, 90, 104))
        return image

    def press(self, event):
        self.start = (event.x_root, event.y_root, self.win.winfo_x(), self.win.winfo_y(), self.win.winfo_width(), self.win.winfo_height())
        if event.x > self.width - 22 and event.y > self.height - 22:
            self.mode = "resize"
        else:
            self.mode = "move"

    def drag(self, event):
        x0, y0, wx, wy, ww, wh = self.start
        dx, dy = event.x_root - x0, event.y_root - y0
        if self.mode == "move":
            self.win.geometry(f"+{wx + dx}+{wy + dy}")
        elif self.mode == "resize":
            w, h = max(260, ww + dx), max(90, wh + dy)
            self.win.geometry(f"{w}x{h}")
            self.canvas.configure(width=w, height=h)
            self.win.after(30, self.draw)

    def destroy(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass


# ---------------------------------------------------------------- fenetre de commande

class App:
    def __init__(self, root):
        import export_video as ev
        import glou_theme as theme
        import polyglot_video as pv
        self.root, self.ev, self.pv, self.theme = root, ev, pv, theme
        root.title(f"{theme.APP_NAME} Direct — traduction en direct")
        self.T = theme.apply(root)
        theme.on_change(self.theme_changed)
        root.geometry("760x620")
        root.minsize(640, 520)
        try:
            root.iconbitmap(str(VIDEO / ("glou.ico" if (VIDEO / "glou.ico").exists() else "polyglot.ico")))
        except tk.TclError:
            pass
        self.styles = ev.load_styles()
        self.phrases = []
        self.started_at = None
        self.audio, self.events = queue.Queue(), queue.Queue()
        self.stop, self.paused = threading.Event(), threading.Event()
        self.capture = self.listener = None
        self.overlay = None
        self.build()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(150, self.poll)

    def build(self):
        theme = self.theme
        header = ttk.Frame(self.root, style="Tool.TFrame", padding=(14, 10))
        header.pack(fill="x")
        self.logo = theme.logo_image(30, self.T)
        self.logo_label = ttk.Label(header, image=self.logo, style="Tool.TLabel")
        self.logo_label.pack(side="left")
        ttk.Label(header, text=f"{theme.APP_NAME} Direct", style="Brand.TLabel").pack(side="left", padx=8)
        ttk.Button(header, text="🎨  Apparence", command=lambda: theme.ThemeDialog(self.root)).pack(side="right")
        pad = {"padx": 12, "pady": 4}
        form = ttk.Frame(self.root, padding=12)
        form.pack(fill="x")
        ttk.Label(form, text="Écouter").grid(row=0, column=0, sticky="w", **pad)
        self.source = ttk.Combobox(form, state="readonly", values=[n for n, _ in SOURCES], width=48)
        self.source.current(0)
        self.source.grid(row=0, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(form, text="Langue parlée").grid(row=1, column=0, sticky="w", **pad)
        # 18/12/2026 : langue parlee = « automatique » + les langues que Whisper sait ecouter (95) ; langue de
        # traduction = les 203 langues de NLLB-200. On peut taper le nom pour chercher (LanguageBox).
        heard = [(n, c) for n, c in self.pv.SOURCES if c == "auto" or c in self.pv.AUDIO_CODES]
        self.spoken = LanguageBox(form, heard, width=24)
        self.spoken.grid(row=1, column=1, sticky="w", **pad)
        ttk.Label(form, text="Traduire en").grid(row=1, column=2, sticky="w", **pad)
        self.target = LanguageBox(form, self.pv.TARGETS, width=24)
        self.target.grid(row=1, column=3, sticky="w", **pad)
        ttk.Label(form, text="Qualité").grid(row=2, column=0, sticky="w", **pad)
        self.quality = ttk.Combobox(form, state="readonly", values=[n for n, _ in QUALITIES], width=40)
        self.quality.current(2)
        self.quality.grid(row=2, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(form, text="Style").grid(row=3, column=0, sticky="w", **pad)
        self.style = ttk.Combobox(form, state="readonly", values=list(self.styles), width=20)
        self.style.set("Classique")
        self.style.grid(row=3, column=1, sticky="w", **pad)
        self.bilingual = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Afficher aussi le texte d'origine", variable=self.bilingual,
                        command=self.restyle).grid(row=3, column=2, columnspan=2, sticky="w", **pad)
        self.style.bind("<<ComboboxSelected>>", lambda e: self.restyle())
        buttons = ttk.Frame(self.root, padding=(12, 0))
        buttons.pack(fill="x")
        self.start_button = ttk.Button(buttons, text="▶  Démarrer", style="Accent.TButton", command=self.start)
        self.start_button.pack(side="left")
        self.pause_button = ttk.Button(buttons, text="⏸  Pause", command=self.pause, state="disabled")
        self.pause_button.pack(side="left", padx=8)
        self.stop_button = ttk.Button(buttons, text="⏹  Arrêter", command=self.finish, state="disabled")
        self.stop_button.pack(side="left")
        self.device = tk.StringVar(value="")
        ttk.Label(buttons, textvariable=self.device, style="Muted.TLabel").pack(side="right")
        self.warning = tk.StringVar(value="")
        ttk.Label(self.root, textvariable=self.warning, style="Warning.TLabel", padding=(12, 4)).pack(fill="x")
        box = ttk.Frame(self.root, padding=(12, 0, 12, 0))
        box.pack(fill="both", expand=True)
        self.text = theme.paint(tk.Text(box, wrap="word", font=("Segoe UI", 11), relief="flat", padx=10, pady=8,
                                        highlightthickness=0, bd=0), bg="surface", fg="text", insertbackground="text")
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set, state="disabled")
        self.style_text(self.T)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.status = tk.StringVar(value="Choisissez la source et les langues, puis Démarrer. Tout reste sur ce PC.")
        ttk.Label(self.root, textvariable=self.status, padding=(12, 6)).pack(fill="x")

    def style_text(self, t):
        self.text.tag_configure("time", foreground=t["accent2"], font=("Segoe UI", 10, "bold"))
        self.text.tag_configure("source", foreground=t["muted"], font=("Segoe UI", 9, "italic"))

    def theme_changed(self, t):
        self.T = t
        self.style_text(t)
        self.logo = self.theme.logo_image(30, t)
        self.logo_label.configure(image=self.logo)

    def settings(self):
        return {"source": SOURCES[self.source.current()][1], "source_language": self.spoken.code(),
                "target": self.target.code(), "model": QUALITIES[self.quality.current()][1]}

    def restyle(self):
        if self.overlay:
            settings = self.settings()
            language = None if settings["source_language"] == "auto" else settings["source_language"]
            self.overlay.configure(self.styles[self.style.get()], settings["target"], language, self.bilingual.get())

    def start(self):
        if self.paused.is_set() and self.listener and self.listener.is_alive():
            self.paused.clear()
            self.status.set("À l'écoute…")
            self.pause_button.configure(state="normal")
            self.start_button.configure(state="disabled")
            return
        settings = self.settings()
        self.stop.clear()
        self.paused.clear()
        self.audio, self.events = queue.Queue(), queue.Queue()
        self.phrases, self.started_at = [], datetime.datetime.now()
        if not self.overlay:
            self.overlay = Overlay(self.root)
        self.restyle()
        self.capture = Capture(settings["source"], self.audio, self.stop)
        self.listener = Listener(self.audio, self.events, self.stop, self.paused, settings)
        self.listener.start()
        self.capture.start()
        for widget in (self.source, self.spoken, self.target, self.quality):
            widget.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.pause_button.configure(state="normal")
        self.stop_button.configure(state="normal")

    def pause(self):
        self.paused.set()
        self.status.set("En pause : le son n'est plus écouté.")
        self.start_button.configure(state="normal", text="▶  Reprendre")
        self.pause_button.configure(state="disabled")

    def finish(self):
        self.stop.set()
        for widget in (self.source, self.quality):
            widget.configure(state="readonly")
        for widget in (self.spoken, self.target):            # listes de langues : on peut y taper pour chercher
            widget.configure(state="normal")
        self.start_button.configure(state="normal", text="▶  Démarrer")
        self.pause_button.configure(state="disabled")
        self.stop_button.configure(state="disabled")
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None
        if self.phrases:
            try:
                paths = save_transcript(self.phrases, self.started_at)
                self.status.set("Transcription enregistrée : " + " et ".join(p.name for p in paths))
                messagebox.showinfo("GUELAGLOU Direct", "Transcription enregistrée :\n" + "\n".join(str(p) for p in paths))
            except Exception as error:
                messagebox.showerror("GUELAGLOU Direct", f"Enregistrement de la transcription impossible : {error}")

    def poll(self):
        while True:
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "phrase":
                self.phrases.append(data)
                self.add_line(data)
                if self.overlay:
                    self.overlay.show(data["original"], data["translation"])
                self.status.set(f"Délai : {data['latency']:.1f} s (moyenne {data['average']:.1f} s) — {len(self.phrases)} phrases")
                if data["slow"]:
                    self.warning.set("⚠ Le PC est trop lent pour le temps réel avec cette qualité : choisissez « Rapide (base) ».")
            elif kind == "status":
                self.status.set(data)
            elif kind == "device":
                self.device.set(data)
            elif kind == "error":
                self.status.set(data)
                messagebox.showerror("GUELAGLOU Direct", data)
                self.finish()
        self.root.after(150, self.poll)

    def add_line(self, data):
        self.text.configure(state="normal")
        self.text.insert("end", data["time"] + "  ", ("time",))
        self.text.insert("end", data["translation"] + "\n")
        if data["original"] != data["translation"]:
            self.text.insert("end", data["original"] + "\n", ("source",))
        self.text.see("end")
        self.text.configure(state="disabled")

    def close(self):
        if self.listener and self.listener.is_alive() and self.phrases:
            if messagebox.askyesno("GUELAGLOU Direct", "Arrêter et enregistrer la transcription avant de fermer ?"):
                self.finish()
        self.stop.set()
        self.root.destroy()


def save_transcript(phrases, started):
    """Documents\\GUELAGLOU Direct\\transcription-AAAAMMJJ-HHMM.txt et .docx (heure, original, traduction)."""
    folder = Path.home() / "Documents" / "GUELAGLOU Direct"
    folder.mkdir(parents=True, exist_ok=True)
    base = folder / f"transcription-{started:%Y%m%d-%H%M}"
    lines = [f"GUELAGLOU Direct — {started:%d/%m/%Y %H:%M}", ""]
    for p in phrases:
        lines.append(f"[{p['time']}] {p['translation']}")
        if p["original"] != p["translation"]:
            lines.append(f"           ({p['original']})")
    txt = base.with_suffix(".txt")
    txt.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    paths = [txt]
    try:
        import docx
        document = docx.Document()
        document.add_heading(f"Transcription GUELAGLOU Direct — {started:%d/%m/%Y %H:%M}", level=1)
        table = document.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        for cell, title in zip(table.rows[0].cells, ("Heure", "Traduction", "Original")):
            cell.text = title
        for p in phrases:
            row = table.add_row().cells
            row[0].text, row[1].text, row[2].text = p["time"], p["translation"], p["original"]
        path = base.with_suffix(".docx")
        document.save(str(path))
        paths.append(path)
    except ImportError:
        log("python-docx absent : transcription en .txt seulement")
    return paths


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
