# GUIDE -- centre d'exportation de GUELAGLOU Video (bouton « Exporter ma vidéo »).
#  - ExportCenter      : fenetre « Exporter ma création » : contenu, destinations (plusieurs a la fois), format,
#                        resolution / ratio / cadrage, qualite, sous-titres, audio et doublage, extrait, langues
#                        en plus, profils, emplacement ; apercu reel (meme rendu que l'export) et recapitulatif.
#  - make_jobs()       : transforme les choix en sorties pour moteur_export.run_job (une par fichier).
#  - SaveDialog        : « Enregistrer votre création » : dossier, nom, chemins complets, droits d'ecriture,
#                        espace libre, taille estimee ; fichiers existants : remplacer / garder les deux / renommer.
#  - ProgressModal     : progression reelle (moteur), etapes, vitesse, temps restant, pause, annulation, reduire.
#  - SuccessModal      : fenetre de reussite animee (coche, cercle, confettis desactivables), recapitulatif reel.
# Preferences : glou_export.json (derniers reglages, dossier par defaut, confettis) ;
# profils : glou_export_profils.json.
"""Centre d'exportation de GUELAGLOU Video."""
import json
import os
import queue
import random
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import export_video as ev
import glou_theme as theme
import glou_ui as ui
import moteur_export as me
import rendu_format as rf
from glou_ui import S, font



class WrapLabel(tk.Label):
    """Texte d'aide qui revient a la ligne selon la largeur REELLE du panneau (18/12/2026). Avant, une largeur
    fixe (640) depassait le panneau sur certains ecrans : la fin des phrases etait coupee a droite."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.bind("<Configure>", lambda e: self.configure(wraplength=max(80, e.width - 4)), add="+")


ROOT = Path(__file__).resolve().parent.parent
PREFS = ROOT / "glou_export.json"
PROFILES = ROOT / "glou_export_profils.json"
VIDEO_FORMATS = ["mp4", "mov", "mkv", "avi", "webm", "gif"]
AUDIO_FORMATS = ["mp3", "wav", "aac", "flac", "m4a", "ogg"]
SUB_FORMATS = ["srt", "ass", "vtt", "ssa"]
TEXT_FORMATS = ["txt", "docx", "pdf", "xlsx", "json", "csv"]
FPS_CHOICES = [(None, "Fréquence d'origine"), (24, "24 i/s"), (25, "25 i/s"), (30, "30 i/s"), (50, "50 i/s"),
               (60, "60 i/s"), (120, "120 i/s")]
AUDIO_BITRATES = [(96_000, "96 kb/s"), (128_000, "128 kb/s"), (160_000, "160 kb/s"), (192_000, "192 kb/s"),
                  (256_000, "256 kb/s"), (320_000, "320 kb/s")]
SAMPLE_RATES = [(None, "Fréquence d'origine (48 kHz)"), (44100, "44,1 kHz"), (48000, "48 kHz")]
SUBS_LANG = [("translation", "Traduction"), ("original", "Texte original"), ("bilingual", "Bilingue (original + traduction)")]
MESSAGES = ["Votre création prend vie !", "Nous préparons votre vidéo pour son meilleur rendu.",
            "Vos sous-titres et votre audio sont en cours de synchronisation.", "Votre vidéo est en cours d'optimisation.",
            "Encore quelques instants, votre création est presque prête !"]
SUCCESS_TITLES = {"video": "Votre vidéo est prête !", "audio": "Votre fichier audio est prêt !",
                  "subtitles": "Vos sous-titres sont prêts !", "transcript": "Votre transcription est prête !"}


def load_json(path, default):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path, data):
    try:
        tmp = Path(path).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def human_size(n):
    n = float(n or 0)
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n:.0f} {unit}" if unit == "octets" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024


def human_time(seconds):
    seconds = int(max(0, seconds or 0))
    if seconds >= 3600:
        return f"{seconds // 3600} h {seconds % 3600 // 60:02d} min"
    if seconds >= 60:
        return f"{seconds // 60} min {seconds % 60:02d} s"
    return f"{seconds} s"


def safe_name(text):
    cleaned = "".join(c if c.isalnum() or c in " -_" else "_" for c in text).strip().replace(" ", "_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "Ma_video"


def parse_clock(text):
    """« 1:23 », « 01:02:03 » ou « 83 » -> secondes (None si vide / invalide)."""
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        parts = [float(p) for p in text.split(":")]
    except ValueError:
        return None
    value = 0.0
    for p in parts:
        value = value * 60 + p
    return value


DEFAULT_STATE = {"content": "video_traduite_st", "destinations": ["original"], "format": "mp4", "codec": "h264",
                 "ratio": "original", "resolution": "original", "custom_w": 1920, "custom_h": 1080, "lock": True,
                 "extra_resolutions": [], "framing": "fit", "zoom": 1.0, "pos_x": 0.0, "pos_y": 0.0, "manual_bg": "blur",
                 "bg_color": "#101018", "bg_color2": "#6D5BA6", "safe": "auto", "auto_text": True,
                 "quality": "high", "bitrate_mbps": 8.0, "crf": 22, "fps": None, "engine": "auto",
                 "audio_bitrate": 192_000, "sample_rate": None, "channels": 2, "style": "Classique",
                 "subs_lang": "translation", "extra_languages": [], "range_on": False, "range_start": "", "range_end": "",
                 "extra_audio": [], "extra_subs": [], "extra_texts": [], "open_folder": True, "folder": "", "base": ""}


# ------------------------------------------------------------------ choix -> sorties

def destination_size(dest_id, src_w, src_h, state):
    """Taille de sortie pour une destination, en tenant compte du ratio / de la resolution choisis."""
    entry = rf.DESTINATION_INDEX.get(dest_id)
    if dest_id == "custom":
        return rf.even(state["custom_w"]), rf.even(state["custom_h"])
    if entry is None or dest_id == "original":
        ratio = rf.ratio_value(state["ratio"])
        if state["ratio"] == "custom":
            ratio = state["custom_w"] / max(1, state["custom_h"])
        res = dict((k, v) for k, _l, v in rf.RESOLUTIONS).get(state["resolution"])
        if state["resolution"] == "custom":
            return rf.even(state["custom_w"]), rf.even(state["custom_h"])
        return rf.output_size(src_w, src_h, ratio, res)
    w, h = entry[2], entry[3]
    res = dict((k, v) for k, _l, v in rf.RESOLUTIONS).get(state["resolution"])
    if res:                                     # resolution imposee : on garde les proportions de la destination
        return rf.output_size(w, h, w / h, res)
    return w, h


def resolution_label(w, h):
    short = min(w, h)
    for value, label in ((4320, "8K"), (2160, "4K"), (1440, "1440p"), (1080, "1080p"), (720, "720p"), (480, "480p"),
                         (360, "360p"), (240, "240p"), (144, "144p")):
        if short >= value * 0.97:
            return label
    return f"{w}x{h}"


def make_jobs(app, state, folder, base):
    """Liste des sorties (dicts pour moteur_export.run_job). Chaque sortie a un nom distinct et parlant."""
    import polyglot_video as pv
    label, kind, settings = me.CONTENTS[state["content"]]
    src_w, src_h = app.size or (1920, 1080)
    target = pv.TARGETS[app.target.current()][1]
    common = {"video": str(app.video), "items": [dict(i) for i in app.items], "language": app.language, "target": target,
              "style": ev.load_styles().get(state["style"]) or ev.load_styles()["Classique"], "duration": app.duration,
              "track": int(app.track_select.get() or 0) if app.tracks else 0, "title": f"Transcription — {Path(app.video).stem}"}
    if state["range_on"]:
        a, b = parse_clock(state["range_start"]), parse_clock(state["range_end"])
        if a is not None or b is not None:
            common["range"] = (a or 0.0, b if b is not None else app.duration)
    languages = [None] + [l for l in state["extra_languages"] if l != target]
    jobs = []

    def add(job, name):
        job = {**common, **job}
        job["destination"] = str(Path(folder) / name)
        jobs.append(job)

    def lang_suffix(code):
        if code is None:
            code = target
        return pv.LANG_NAMES.get(code, code).capitalize().replace(" ", "_")

    def video_jobs(content_settings, lang):
        dests = state["destinations"] or ["original"]
        for dest in dests:
            w, h = destination_size(dest, src_w, src_h, state)
            sizes = [(w, h)]
            for extra in state["extra_resolutions"]:
                res = dict((k, v) for k, _l, v in rf.RESOLUTIONS).get(extra)
                if res:
                    size = rf.output_size(w, h, w / h, res)
                    if size not in sizes:
                        sizes.append(size)
            entry = rf.DESTINATION_INDEX.get(dest)
            safe = state["safe"]
            if safe == "auto":
                safe = entry[5] if entry else None
            elif safe == "aucune":
                safe = None
            for (ow, oh) in sizes:
                framing = {"mode": state["framing"], "zoom": state["zoom"], "x": state["pos_x"], "y": state["pos_y"],
                           "color": state["bg_color"], "color2": state["bg_color2"], "fond": state.get("manual_bg", "blur")}
                job = {"kind": "video", "format": state["format"], "codec": state["codec"] if state["format"] != "gif" else "gif",
                       "size": (ow, oh), "framing": framing, "safe": safe, "auto_text": state["auto_text"],
                       "quality": state["quality"], "engine": state["engine"], "fps": state["fps"],
                       "audio_bitrate": state["audio_bitrate"], "sample_rate": state["sample_rate"],
                       "channels": state["channels"], "subs_lang": state["subs_lang"]}
                if state["quality"] == "custom":
                    job["bitrate"] = int(state["bitrate_mbps"] * 1_000_000)
                    job["crf"] = int(state["crf"])
                if state["quality"] == "lossless" and state["format"] == "mkv":
                    job["codec"], job["audio_codec"] = "ffv1", "flac"
                job.update(content_settings)
                if lang:
                    job["translate_to"] = lang
                dest_name = "Original" if dest == "original" else (entry[1] if entry else dest)
                name = f"{base}_{safe_name(dest_name)}_{resolution_label(ow, oh)}"
                if lang:
                    name += f"_{lang_suffix(lang)}"
                add(job, name + me.FORMATS[state["format"]][2])

    def file_job(kind_, fmt, settings_, suffix, lang=None):
        job = {"kind": kind_, "format": fmt, "subs_lang": state["subs_lang"]}
        job.update(settings_)
        if lang:
            job["translate_to"] = lang
        add(job, f"{base}_{suffix}{me.FORMATS[fmt][2]}")

    for lang in languages:
        if kind == "video":
            video_jobs(settings, lang)
        elif kind == "bundle":
            video_jobs(me.CONTENTS["video_traduite_st"][2], lang)
            file_job("subtitles", "srt", {"subs_lang": "translation"}, lang_suffix(lang), lang)
            file_job("transcript", "txt", {"subs_lang": "bilingual"}, f"transcription_{lang_suffix(lang)}", lang)
        elif kind == "subtitles":
            fmt = state["format"] if state["format"] in SUB_FORMATS else "srt"
            word = "original" if settings["subs_lang"] == "original" else lang_suffix(lang)
            file_job("subtitles", fmt, settings, f"{word}", lang)
        elif kind == "transcript":
            fmt = state["format"] if state["format"] in TEXT_FORMATS else "txt"
            file_job("transcript", fmt, settings, f"transcription_{settings['subs_lang']}_{lang_suffix(lang)}", lang)
        elif kind == "audio" and lang is None:
            fmt = state["format"] if state["format"] in AUDIO_FORMATS else "mp3"
            word = "audio_original" if settings["audio"] == "original" else f"voix_{lang_suffix(None)}"
            file_job("audio", fmt, {**settings, "audio_bitrate": state["audio_bitrate"],
                                    "sample_rate": state["sample_rate"], "channels": state["channels"]}, word)
        # fichiers en plus (cases a cocher)
        for fmt in state["extra_subs"]:
            if kind == "subtitles" and fmt == state["format"]:
                continue
            file_job("subtitles", fmt, {"subs_lang": state["subs_lang"] if state["subs_lang"] != "bilingual" else "translation"},
                     lang_suffix(lang), lang)
        for fmt in state["extra_texts"]:
            if kind == "transcript" and fmt == state["format"]:
                continue
            file_job("transcript", fmt, {"subs_lang": "bilingual"}, f"transcription_{lang_suffix(lang)}", lang)
        if lang is None:
            for fmt in state["extra_audio"]:
                if kind == "audio" and fmt == state["format"]:
                    continue
                file_job("audio", fmt, {"audio": "original", "audio_bitrate": state["audio_bitrate"],
                                        "sample_rate": state["sample_rate"], "channels": state["channels"]}, "audio_original")
    # noms identiques (ex. deux destinations de meme taille) : on numerote
    seen = {}
    for job in jobs:
        path = Path(job["destination"])
        key = str(path).lower()
        if key in seen:
            seen[key] += 1
            job["destination"] = str(path.with_name(f"{path.stem}_{seen[key]}{path.suffix}"))
        else:
            seen[key] = 1
    return jobs


def estimate_job(job, duration):
    a, b = job.get("range") or (0.0, duration)
    span = max(0.5, (b or duration) - (a or 0.0))
    w, h = job.get("size") or (1920, 1080)
    fps = job.get("fps") or 30
    size, seconds = me.estimate(span, w, h, fps, job.get("quality", "high"), job.get("bitrate"),
                                job.get("audio_bitrate", 192_000), job.get("codec", "h264"), job["kind"],
                                job.get("engine", "auto"))
    if job.get("translate_to"):
        seconds += max(3, len(job.get("items", [])) * 0.4)
    if str(job.get("audio", "")).startswith("dub"):
        seconds += max(5, span * 0.9)
    return size, seconds


# ------------------------------------------------------------------ fenetre « Exporter ma creation »

class ExportCenter:
    _open = None

    def __init__(self, app):
        if ExportCenter._open is not None:
            try:
                ExportCenter._open.win.deiconify()
                ExportCenter._open.win.lift()
                return
            except Exception:
                ExportCenter._open = None
        ExportCenter._open = self
        self.app = app
        self.root = app.root
        prefs = load_json(PREFS, {})
        self.state = dict(DEFAULT_STATE)
        self.state.update({k: v for k, v in prefs.get("derniers", {}).items() if k in DEFAULT_STATE})
        if "derniers" not in prefs and getattr(app, "capacity", {}).get("niveau") == "modeste":
            self.state["quality"] = "standard"
        if not self.state["folder"] or not Path(self.state["folder"]).is_dir():
            self.state["folder"] = prefs.get("dossier_defaut") or (
                str(Path.home() / "Videos") if str(app.video).lower().endswith(".lien") else str(Path(app.video).parent))
        self.frame = None
        self._preview_job = None
        self.win = tk.Toplevel(self.root)
        self.win.title(f"{theme.APP_NAME} — Exporter ma création")
        self.win.transient(self.root)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(S(self.root, 1360), sw - 40), min(S(self.root, 880), sh - 80)
        self.win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        self.win.minsize(S(self.root, 980), S(self.root, 600))
        theme.paint(self.win, bg="bg")
        ui.follow_titlebar(self.win)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        try:
            self.win.iconbitmap(str(ROOT / "video-locale" / "glou.ico"))
        except Exception:
            pass
        if not me.CAPS.load():
            threading.Thread(target=self._detect, daemon=True).start()
        self.build()
        self.refresh()
        threading.Thread(target=self._grab_frame, daemon=True).start()

    def _detect(self):
        me.CAPS.detect()
        try:
            self.win.after(0, self.refresh)
        except Exception:
            pass

    def _grab_frame(self):
        try:
            position = self.app.audio.position() if self.app.audio else 1.0
            if self.app.size:
                self.frame = ev.grab_frame(self.app.video, max(0.5, position))
                self.frame_time = position
        except Exception:
            self.frame = None
        try:
            self.win.after(0, self.update_preview)
        except Exception:
            pass

    # ---- construction
    def build(self):
        root = self.root
        outer = theme.paint(tk.Frame(self.win), bg="bg")
        outer.pack(fill="both", expand=True, padx=S(root, 20), pady=(S(root, 16), S(root, 14)))
        head = theme.paint(tk.Frame(outer), bg="bg")
        head.pack(fill="x")
        words = theme.paint(tk.Frame(head), bg="bg")
        words.pack(side="left", fill="x", expand=True)
        theme.paint(tk.Label(words, text="Exporter ma création", font=font("title"), anchor="w"), bg="bg", fg="text").pack(fill="x")
        theme.paint(tk.Label(words, text=f"{Path(self.app.video).name} · {human_time(self.app.duration)} · "
                                         f"{len(self.app.items)} phrases traduites", font=font("small"), anchor="w"),
                    bg="bg", fg="muted").pack(fill="x")
        tools = theme.paint(tk.Frame(head), bg="bg")
        tools.pack(side="right")
        self.profile_button = ui.Button(tools, "Profils", "layers", self.profiles_menu,
                                        tooltip="Enregistrer ou réutiliser des réglages")
        self.top_export_button = ui.Button(tools, "Exporter", "download", self.start, variant="primary",
                                           tooltip="Lancer l'enregistrement des fichiers choisis")
        self.top_export_button.pack(side="right", padx=(S(root, 8), 0))
        self.profile_button.pack(side="right")
        ui.Button(tools, "Réglages par défaut", "reset", self.reset_state).pack(side="right", padx=(0, S(root, 8)))
        # Reduire / developper toutes les sections, et agrandir toute la fenetre (plein ecran de travail)
        self.fold_all_button = ui.Button(tools, "Tout réduire", "chevron-up", self.toggle_all_sections,
                                         tooltip="Réduire ou développer toutes les sections")
        self.fold_all_button.pack(side="right", padx=(0, S(root, 8)))
        self.window_button = ui.IconButton(tools, "maximize", self.toggle_window_size,
                                           "Agrandir / réduire la fenêtre d'export", variant="secondary")
        self.window_button.pack(side="right", padx=(0, S(root, 8)))
        self.win.bind("<F11>", lambda e: self.toggle_window_size())
        body = theme.paint(tk.Frame(outer), bg="bg")
        body.pack(fill="both", expand=True, pady=(S(root, 12), 0))
        # navigation
        nav = theme.paint(tk.Frame(body), bg="bg")
        nav.pack(side="left", fill="y")
        self.area = ui.ScrollArea(body, bg="bg")
        right = theme.paint(tk.Frame(body, width=S(root, 420)), bg="bg")
        right.pack(side="right", fill="y", padx=(S(root, 14), 0))
        right.pack_propagate(False)
        self.area.pack(side="left", fill="both", expand=True, padx=(S(root, 10), 0))
        inner = self.area.inner
        self.sections = {}
        for key, label, icon_name, builder in (
                ("contenu", "Contenu", "layers", self.build_content), ("destination", "Destination", "share", self.build_destinations),
                ("format", "Format", "film", self.build_format), ("resolution", "Résolution et cadrage", "crop", self.build_resolution),
                ("qualite", "Qualité", "gauge", self.build_quality), ("soustitres", "Sous-titres", "captions", self.build_subtitles),
                ("audio", "Audio et doublage", "music", self.build_audio), ("avance", "Paramètres avancés", "sliders", self.build_advanced),
                ("enregistrement", "Emplacement", "folder", self.build_location)):
            card = ui.Card(inner, padding=18, radius=16)
            card.pack(fill="x", pady=(0, S(root, 12)), padx=(0, S(root, 6)))
            title = theme.paint(tk.Frame(card.body), bg="surface")
            title.pack(fill="x", pady=(0, S(root, 10)))
            img = ui.icon(icon_name, S(root, 20), theme.current()["accent"])
            lab = theme.paint(tk.Label(title, image=img), bg="surface")
            lab.image = img
            lab.pack(side="left")
            name_label = theme.paint(tk.Label(title, text=label, font=font("section"), cursor="hand2"), bg="surface", fg="text")
            name_label.pack(side="left", padx=(S(root, 8), 0))
            content = theme.paint(tk.Frame(card.body), bg="surface")
            content.pack(fill="x")
            builder(content)
            fold = ui.IconButton(title, "chevron-up", lambda k=key: self.toggle_section(k),
                                 "Réduire / développer cette section", size="sm", bg="surface")
            fold.pack(side="right")
            for widget in (title, name_label, lab):
                widget.bind("<Button-1>", lambda e, k=key: self.toggle_section(k))
            card.fold = (title, content, fold)
            self.sections[key] = card
            ui.Button(nav, label, icon_name, lambda c=card: self.scroll_to(c), variant="ghost", size="sm", width=200,
                      bg="bg").pack(fill="x", pady=1)
            nav.winfo_children()[-1].align = "left"
            nav.winfo_children()[-1].draw()
        for key in load_json(PREFS, {}).get("sections_reduites", []):
            if key in self.sections:
                self.toggle_section(key, save=False)
        # droite : apercu + recapitulatif + bouton
        preview_card = ui.Card(right, padding=12, radius=16)
        preview_card.pack(fill="x")
        theme.paint(tk.Label(preview_card.body, text="Aperçu du rendu final", font=font("card"), anchor="w"),
                    bg="surface", fg="text").pack(fill="x")
        self.preview = tk.Canvas(preview_card.body, width=S(root, 390), height=S(root, 300), highlightthickness=0, bd=0,
                                 cursor="fleur")
        theme.paint(self.preview, bg="surface")
        self.preview.pack(pady=(S(root, 8), 0))
        # Zoom / deplacement directement dans l'apercu : molette = zoom, glisser = deplacer l'image
        self.preview.bind("<MouseWheel>", self.wheel_zoom)
        self.preview.bind("<ButtonPress-1>", self.drag_start)
        self.preview.bind("<B1-Motion>", self.drag_move)
        self.preview.bind("<ButtonRelease-1>", lambda e: self.update_preview())
        zoom_bar = theme.paint(tk.Frame(preview_card.body), bg="surface")
        zoom_bar.pack(fill="x", pady=(S(root, 8), 0))
        ui.IconButton(zoom_bar, "zoom-out", lambda: self.zoom_by(1 / 1.15), "Dézoomer (voir plus de l'image)", size="sm",
                      bg="surface").pack(side="left")
        self.zoom_label = theme.paint(tk.Label(zoom_bar, font=font("label"), width=6), bg="surface", fg="text")
        self.zoom_label.pack(side="left")
        ui.IconButton(zoom_bar, "zoom-in", lambda: self.zoom_by(1.15), "Zoomer (agrandir l'image)", size="sm",
                      bg="surface").pack(side="left")
        ui.Button(zoom_bar, "Ajuster", None, lambda: self.zoom_preset("fit"), size="sm", bg="surface",
                  tooltip="Toute l'image visible dans le format").pack(side="left", padx=(S(root, 8), 0))
        ui.Button(zoom_bar, "Remplir", None, lambda: self.zoom_preset("fill"), size="sm", bg="surface",
                  tooltip="L'image remplit tout le format (les bords sont coupés)").pack(side="left", padx=(S(root, 4), 0))
        ui.IconButton(zoom_bar, "reset", lambda: self.zoom_preset("reset"), "Revenir au cadrage choisi au départ", size="sm",
                      bg="surface").pack(side="left", padx=(S(root, 4), 0))
        theme.paint(tk.Label(preview_card.body, text="Molette : zoomer / dézoomer · Glisser : déplacer l'image",
                             font=font("tiny"), anchor="w"), bg="surface", fg="muted").pack(fill="x", pady=(S(root, 4), 0))
        # Previsualisation : un court extrait fabrique avec exactement les reglages de l'export, puis lu.
        trial = theme.paint(tk.Frame(preview_card.body), bg="surface")
        trial.pack(fill="x", pady=(S(root, 10), 0))
        self.trial_button = ui.Button(trial, "Prévisualiser", "play", self.preview_export, variant="outline", size="sm",
                                      bg="surface", tooltip="Fabrique un court extrait avec tous vos réglages "
                                                             "(cadrage, sous-titres, doublage, qualité) et le lit")
        self.trial_button.pack(side="left")
        self.trial_length = ui.Select(trial, [(10, "10 s"), (20, "20 s"), (30, "30 s"), (60, "1 min")], 20, bg="surface",
                                      width=96, size="sm", title="Durée de l'extrait")
        self.trial_length.pack(side="left", padx=(S(root, 6), 0))
        self.trial_label = theme.paint(tk.Label(preview_card.body, font=font("tiny"), anchor="w", justify="left",
                                                text="À partir du début de l'extrait choisi, ou de la position de lecture."),
                                       bg="surface", fg="muted")
        self.trial_label.pack(fill="x", pady=(S(root, 4), 0))
        self._trial = None
        summary = ui.Card(right, padding=14, radius=16)
        summary.pack(fill="both", expand=True, pady=(S(root, 10), S(root, 10)))
        theme.paint(tk.Label(summary.body, text="Récapitulatif", font=font("card"), anchor="w"), bg="surface", fg="text").pack(fill="x")
        self.summary = theme.paint(tk.Label(summary.body, font=font("small"), anchor="nw", justify="left"), bg="surface", fg="text")
        self.summary.pack(fill="both", expand=True, pady=(S(root, 6), 0))
        summary.body.bind("<Configure>", lambda e: self.summary.configure(wraplength=max(200, e.width - 4)))
        self.warning = theme.paint(tk.Label(right, font=font("small"), anchor="w", justify="left", wraplength=S(root, 400)),
                                   bg="bg", fg="warning")
        self.export_button = ui.Button(right, "Exporter", "download", self.start, variant="primary", size="lg",
                                       tooltip="Lancer l'enregistrement des fichiers choisis")
        self.export_button.pack(side="bottom", fill="x", pady=(S(root, 8), 0), before=summary)   # jamais cache
        self.warning.pack(side="bottom", fill="x", before=summary)

    # ---- sections repliables et taille de la fenetre
    def toggle_section(self, key, open_=None, save=True):
        card = self.sections[key]
        title, content, fold = card.fold
        is_open = bool(content.winfo_manager())
        want = (not is_open) if open_ is None else open_
        if want and not is_open:
            content.pack(fill="x", after=title)
            title.pack_configure(pady=(0, S(self.root, 10)))
        elif not want and is_open:
            content.pack_forget()
            title.pack_configure(pady=0)
        fold.set_text(icon_name="chevron-up" if want else "chevron-down")
        self.area.update_idletasks()
        try:
            self.area.bar.draw()
        except Exception:
            pass
        self._update_fold_all()
        if save:
            prefs = load_json(PREFS, {})
            prefs["sections_reduites"] = [k for k, c in self.sections.items() if not c.fold[1].winfo_manager()]
            save_json(PREFS, prefs)

    def _update_fold_all(self):
        if not hasattr(self, "fold_all_button"):
            return
        any_open = any(c.fold[1].winfo_manager() for c in self.sections.values())
        self.fold_all_button.set_text("Tout réduire" if any_open else "Tout développer",
                                      icon_name="chevron-up" if any_open else "chevron-down")

    def toggle_all_sections(self):
        any_open = any(c.fold[1].winfo_manager() for c in self.sections.values())
        keys = list(self.sections)
        for key in keys[:-1]:
            self.toggle_section(key, open_=not any_open, save=False)
        self.toggle_section(keys[-1], open_=not any_open, save=True)
        self.area.canvas.yview_moveto(0)

    def toggle_window_size(self):
        try:
            zoomed = self.win.state() == "zoomed"
            self.win.state("normal" if zoomed else "zoomed")
            self.window_button.set_text(icon_name="maximize" if zoomed else "minimize")
        except tk.TclError:
            pass

    def scroll_to(self, card):
        for key, value in self.sections.items():
            if value is card and not card.fold[1].winfo_manager():
                self.toggle_section(key, open_=True)
        self.area.update_idletasks()
        total = max(1, self.area.inner.winfo_height())
        self.area.canvas.yview_moveto(card.winfo_y() / total)
        self.area.bar.draw()

    def row(self, parent, label, hint=None):
        frame = theme.paint(tk.Frame(parent), bg="surface")
        frame.pack(fill="x", pady=S(self.root, 5))
        words = theme.paint(tk.Frame(frame), bg="surface")
        words.pack(side="left", fill="x", expand=True)
        theme.paint(tk.Label(words, text=label, font=font("label"), anchor="w"), bg="surface", fg="text").pack(fill="x")
        if hint:
            theme.paint(tk.Label(words, text=hint, font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 420)),
                        bg="surface", fg="muted").pack(fill="x")
        right = theme.paint(tk.Frame(frame), bg="surface")
        right.pack(side="right")
        return right

    def set(self, key, value, refresh=True):
        self.state[key] = value
        if refresh:
            self.refresh()

    def select(self, parent, key, values, width=260, command=None, title=None):
        widget = ui.Select(parent, values, self.state[key], command=lambda v: (self.set(key, v), command and command()),
                           bg="surface", width=width, title=title)
        widget.pack(side="right")
        return widget

    def toggle(self, parent, key, command=None):
        var = tk.BooleanVar(value=bool(self.state[key]))
        ui.Toggle(parent, var, command=lambda: (self.set(key, var.get()), command and command()), bg="surface").pack(side="right")
        return var

    def chips(self, parent, key, options, more=None):
        """Petites cases a cocher (plusieurs choix) : options = [(valeur, libelle)]. Les cases vont a la ligne
        quand la place manque (toutes restent visibles). more = autres choix proposes par « Autre langue… »."""
        frame = theme.paint(tk.Frame(parent, height=S(self.root, 40)), bg="surface")
        frame.pack(fill="x", pady=(S(self.root, 2), S(self.root, 6)))
        frame.pack_propagate(False)
        buttons = {}
        shown = list(options)
        labels = dict(options + (more or []))
        for value in self.state[key]:                      # langue ajoutee avec « Autre langue… » lors d'un export precedent
            if value not in dict(shown) and value in labels:
                shown.append((value, labels[value]))

        def toggle(value):
            values = list(self.state[key])
            values.remove(value) if value in values else values.append(value)
            self.set(key, values)
            paint()

        def paint():
            for value, button in buttons.items():
                button.set_text(icon_name="check" if value in self.state[key] else "plus",
                                variant="primary" if value in self.state[key] else "outline")

        def add(value, label):
            button = ui.Button(frame, label, "plus", lambda v=value: toggle(v), variant="outline", size="sm", bg="surface")
            buttons[value] = button
            return button

        def layout(event=None):
            width = frame.winfo_width()
            if width < 60:
                return
            gap = S(self.root, 6)
            x = y = line = 0
            widgets = list(buttons.values()) + ([extra] if extra else [])
            for widget in widgets:
                w, h = widget.winfo_reqwidth(), widget.winfo_reqheight()
                if x and x + w > width:
                    x, y = 0, y + line + gap
                    line = 0
                widget.place(x=x, y=y)
                x += w + gap
                line = max(line, h)
            height = y + line + 4
            if abs(int(frame.cget("height")) - height) > 1:
                frame.configure(height=height)

        def choose_more():
            remaining = [(v, l) for v, l in (more or []) if v not in buttons]
            if not remaining:
                return

            def picked(value):
                add(value, labels[value])
                toggle(value)
                frame.after_idle(layout)
            ui.Dropdown(extra, remaining, None, picked, title="Ajouter une langue d'export")

        for value, label in shown:
            add(value, label)
        extra = ui.Button(frame, "Autre langue…", "languages", choose_more, variant="ghost", size="sm",
                          bg="surface") if more else None
        paint()
        frame.bind("<Configure>", layout, add="+")
        frame.after_idle(layout)
        return frame

    def build_content(self, b):
        right = self.row(b, "Ce que vous exportez", "Vidéo, audio, sous-titres ou transcription.")
        values = [(k, v[0]) for k, v in me.CONTENTS.items()]
        self.content_select = ui.Select(right, values, self.state["content"], command=self.content_changed, bg="surface",
                                        width=330, title="Contenu à exporter")
        self.content_select.pack(side="right")
        right = self.row(b, "Extrait seulement", "Exporter seulement un passage (début et fin, ex. 1:05 et 2:30).")
        self.range_var = self.toggle(right, "range_on", self.refresh_range)
        self.range_box = theme.paint(tk.Frame(b), bg="surface")
        self.range_box.pack(fill="x")
        theme.paint(tk.Label(self.range_box, text="Début", font=font("small")), bg="surface", fg="muted").pack(side="left")
        self.range_a = tk.StringVar(value=self.state["range_start"] or "0:00")
        ttk.Entry(self.range_box, textvariable=self.range_a, width=10).pack(side="left", padx=(S(self.root, 6), S(self.root, 14)))
        theme.paint(tk.Label(self.range_box, text="Fin", font=font("small")), bg="surface", fg="muted").pack(side="left")
        position = self.app.audio.position() if self.app.audio else 0
        self.range_b = tk.StringVar(value=self.state["range_end"] or vui_clock(self.app.duration))
        ttk.Entry(self.range_box, textvariable=self.range_b, width=10).pack(side="left", padx=(S(self.root, 6), S(self.root, 14)))
        ui.Button(self.range_box, "Début = position actuelle", "clock",
                  lambda: (self.range_a.set(vui_clock(self.app.audio.position() if self.app.audio else 0)), self.refresh()),
                  size="sm", bg="surface").pack(side="left")
        for var in (self.range_a, self.range_b):
            var.trace_add("write", lambda *a: self.refresh())
        self.refresh_range()

    def refresh_range(self):
        if self.state["range_on"]:
            self.range_box.pack(fill="x", pady=(0, S(self.root, 4)))
        else:
            self.range_box.pack_forget()

    def content_changed(self, value):
        self.state["content"] = value
        kind = me.CONTENTS[value][1]
        if kind == "audio" and self.state["format"] not in AUDIO_FORMATS:
            self.state["format"] = "mp3"
        elif kind == "subtitles" and self.state["format"] not in SUB_FORMATS:
            self.state["format"] = "srt"
        elif kind == "transcript" and self.state["format"] not in TEXT_FORMATS:
            self.state["format"] = "docx"
        elif kind in ("video", "bundle") and self.state["format"] not in VIDEO_FORMATS:
            self.state["format"] = "mp4"
        self.redraw_formats()
        self.refresh()

    def build_destinations(self, b):
        theme.paint(WrapLabel(b, text="Choisissez une ou plusieurs destinations : chaque destination donne sa propre vidéo, "
                                     "avec son cadrage et ses sous-titres adaptés.", font=font("small"), anchor="w",
                             justify="left", wraplength=S(self.root, 640)), bg="surface", fg="muted").pack(fill="x")
        self.dest_cards = {}
        for group, entries in rf.DESTINATIONS:
            theme.paint(tk.Label(b, text=group, font=font("label"), anchor="w"), bg="surface", fg="text").pack(
                fill="x", pady=(S(self.root, 10), S(self.root, 4)))
            grid = theme.paint(tk.Frame(b), bg="surface")
            grid.pack(fill="x")
            for index, entry in enumerate(entries):
                card = DestinationCard(grid, self, entry)
                card.grid(row=index // 3, column=index % 3, padx=(0, S(self.root, 8)), pady=S(self.root, 4), sticky="w")
                self.dest_cards[entry[0]] = card

    def toggle_destination(self, dest):
        dests = list(self.state["destinations"])
        if dest in dests:
            dests.remove(dest)
        else:
            dests.append(dest)
        if dest == "original" and dest in dests:
            pass
        self.state["destinations"] = dests or ["original"]
        for card in self.dest_cards.values():
            card.draw()
        self.refresh()

    def build_format(self, b):
        self.format_frame = theme.paint(tk.Frame(b), bg="surface")
        self.format_frame.pack(fill="x")
        right = self.row(b, "Codec vidéo", "H.264 : le plus compatible. H.265 et AV1 : fichiers plus légers. VP9 : WebM.")
        self.codec_select = ui.Select(right, [("h264", "H.264")], self.state["codec"],
                                      command=lambda v: self.set("codec", v), bg="surface", width=260, title="Codec vidéo")
        self.codec_select.pack(side="right")
        theme.paint(tk.Label(b, text="Fichiers en plus (cochez-en autant que vous voulez)", font=font("label"), anchor="w"),
                    bg="surface", fg="text").pack(fill="x", pady=(S(self.root, 10), 0))
        theme.paint(tk.Label(b, text="Sous-titres", font=font("small"), anchor="w"), bg="surface", fg="muted").pack(fill="x")
        self.chips(b, "extra_subs", [(f, me.FORMATS[f][0]) for f in SUB_FORMATS])
        theme.paint(tk.Label(b, text="Transcription", font=font("small"), anchor="w"), bg="surface", fg="muted").pack(fill="x")
        self.chips(b, "extra_texts", [(f, me.FORMATS[f][0]) for f in TEXT_FORMATS])
        theme.paint(tk.Label(b, text="Audio (son d'origine)", font=font("small"), anchor="w"), bg="surface", fg="muted").pack(fill="x")
        self.chips(b, "extra_audio", [(f, me.FORMATS[f][0]) for f in AUDIO_FORMATS])
        self.redraw_formats()

    def redraw_formats(self):
        for child in self.format_frame.winfo_children():
            child.destroy()
        kind = me.CONTENTS[self.state["content"]][1]
        group = {"video": VIDEO_FORMATS, "bundle": VIDEO_FORMATS, "audio": AUDIO_FORMATS, "subtitles": SUB_FORMATS,
                 "transcript": TEXT_FORMATS}[kind]
        theme.paint(tk.Label(self.format_frame, text="Format du fichier principal", font=font("label"), anchor="w"),
                    bg="surface", fg="text").pack(fill="x")
        grid = theme.paint(tk.Frame(self.format_frame), bg="surface")
        grid.pack(fill="x", pady=(S(self.root, 6), S(self.root, 6)))
        self.format_cards = []
        for index, fmt in enumerate(group):
            card = FormatCard(grid, self, fmt)
            card.grid(row=index // 3, column=index % 3, padx=(0, S(self.root, 8)), pady=S(self.root, 4), sticky="w")
            self.format_cards.append(card)

    def choose_format(self, fmt):
        self.state["format"] = fmt
        codecs = me.CONTAINER_CODECS.get(fmt, [])
        if codecs and self.state["codec"] not in codecs:
            self.state["codec"] = codecs[0]
        for card in self.format_cards:
            card.draw()
        self.refresh()

    def build_resolution(self, b):
        right = self.row(b, "Proportions (ratio)")
        self.select(right, "ratio", [(k, l) for k, l, _v in rf.RATIOS], 200, title="Ratio")
        right = self.row(b, "Résolution", "Le « p » est le nombre de lignes du côté court (1080p = Full HD).")
        self.select(right, "resolution", [(k, l) for k, l, _v in rf.RESOLUTIONS], 200, title="Résolution")
        right = self.row(b, "Dimensions personnalisées", "Utilisées pour « Personnalisé » / « Personnalisée » et « Format personnalisé ».")
        self.w_var = tk.StringVar(value=str(self.state["custom_w"]))
        self.h_var = tk.StringVar(value=str(self.state["custom_h"]))
        ttk.Entry(right, textvariable=self.w_var, width=7).pack(side="left")
        theme.paint(tk.Label(right, text="×", font=font("body")), bg="surface", fg="muted").pack(side="left", padx=S(self.root, 4))
        ttk.Entry(right, textvariable=self.h_var, width=7).pack(side="left")
        self.lock_button = ui.IconButton(right, "lock" if self.state["lock"] else "unlock", self.toggle_lock,
                                         "Verrouiller les proportions", size="sm", bg="surface")
        self.lock_button.pack(side="left", padx=(S(self.root, 6), 0))
        ui.IconButton(right, "swap", self.swap_size, "Inverser largeur / hauteur", size="sm", bg="surface").pack(side="left")
        ui.IconButton(right, "reset", self.original_size, "Revenir au format d'origine", size="sm", bg="surface").pack(side="left")
        self._last_wh = (self.state["custom_w"], self.state["custom_h"])
        self.w_var.trace_add("write", lambda *a: self.size_typed("w"))
        self.h_var.trace_add("write", lambda *a: self.size_typed("h"))
        theme.paint(tk.Label(b, text="Exporter aussi en", font=font("label"), anchor="w"), bg="surface", fg="text").pack(
            fill="x", pady=(S(self.root, 8), 0))
        self.chips(b, "extra_resolutions", [("720", "720p"), ("1080", "1080p"), ("1440", "1440p"), ("2160", "4K")])
        right = self.row(b, "Cadrage", "Comment la vidéo remplit le nouveau format.")
        self.framing_select = self.select(right, "framing", [(k, l) for k, l, _d in rf.FRAMINGS], 260, self.refresh_framing,
                                          title="Cadrage")
        self.framing_hint = theme.paint(tk.Label(b, font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 620)),
                                        bg="surface", fg="muted")
        self.framing_hint.pack(fill="x")
        self.manual_box = theme.paint(tk.Frame(b), bg="surface")
        self.manual_vars = {}
        for key, label, lo, hi in (("zoom", "Zoom (1 = remplit le format)", 0.2, 4.0), ("pos_x", "Position horizontale", -1.0, 1.0),
                                   ("pos_y", "Position verticale", -1.0, 1.0)):
            line = theme.paint(tk.Frame(self.manual_box), bg="surface")
            line.pack(fill="x", pady=2)
            theme.paint(tk.Label(line, text=label, font=font("small"), width=26, anchor="w"), bg="surface", fg="muted").pack(side="left")
            var = tk.DoubleVar(value=self.state[key])
            ui.Slider(line, lo, hi, var, command=lambda v, k=key: self.set(k, round(v, 3)), length=260, bg="surface").pack(side="left")
            self.manual_vars[key] = var
        line = theme.paint(tk.Frame(self.manual_box), bg="surface")
        line.pack(fill="x", pady=(S(self.root, 4), 2))
        theme.paint(tk.Label(line, text="Fond quand on dézoome", font=font("small"), width=26, anchor="w"), bg="surface",
                    fg="muted").pack(side="left")
        self.manual_bg_var = tk.StringVar(value=self.state.get("manual_bg", "blur"))
        ui.Segmented(line, [("blur", "Flou", None), ("color", "Couleur", None), ("gradient", "Dégradé", None)],
                     self.manual_bg_var, command=lambda: (self.set("manual_bg", self.manual_bg_var.get()), self.refresh_framing()),
                     bg="surface", size="sm").pack(side="left")
        self.color_box = theme.paint(tk.Frame(b), bg="surface")
        for key, label in (("bg_color", "Couleur du fond"), ("bg_color2", "Seconde couleur (dégradé)")):
            ui.Button(self.color_box, label, "palette", lambda k=key: self.pick_color(k), size="sm", bg="surface").pack(
                side="left", padx=(0, S(self.root, 8)))
        right = self.row(b, "Zones de sécurité", "Garde les sous-titres hors des boutons des réseaux sociaux. « Auto » suit la destination.")
        self.select(right, "safe", [("auto", "Auto (selon la destination)"), ("aucune", "Aucune")] +
                    [(n, n) for n in rf.SAFE_ZONES], 260, title="Zones de sécurité")
        right = self.row(b, "Adapter les sous-titres automatiquement", "Taille, retours à la ligne et marges recalculés pour chaque format.")
        self.toggle(right, "auto_text")
        self.refresh_framing()

    def refresh_framing(self):
        description = dict((k, d) for k, _l, d in rf.FRAMINGS).get(self.state["framing"], "")
        if self.state["framing"] == "smart":
            description += " Les visages trouvés par l'IA (OpenCV) guident le cadre."
        if self.state["framing"] == "stretch":
            description += " Attention : les personnes paraîtront déformées."
        self.framing_hint.configure(text=description)
        self.manual_box.pack_forget()
        self.color_box.pack_forget()
        if self.state["framing"] == "manual":
            self.manual_box.pack(fill="x", after=self.framing_hint)
        if self.state["framing"] in ("color", "gradient") or \
                (self.state["framing"] == "manual" and self.state.get("manual_bg") in ("color", "gradient")):
            self.color_box.pack(fill="x", after=self.manual_box if self.state["framing"] == "manual" else self.framing_hint,
                                pady=(S(self.root, 4), 0))

    def pick_color(self, key):
        import glou_apparence
        color = glou_apparence.ColorPicker(self.win, self.state[key], "Couleur du fond").show()
        if color:
            self.set(key, color)

    def toggle_lock(self):
        self.state["lock"] = not self.state["lock"]
        self.lock_button.set_text(icon_name="lock" if self.state["lock"] else "unlock")

    def size_typed(self, which):
        try:
            w, h = int(self.w_var.get()), int(self.h_var.get())
        except ValueError:
            return
        if w < 16 or h < 16 or w > 7680 * 2 or h > 7680 * 2:
            return
        if self.state["lock"] and getattr(self, "_typing", False) is False:
            lw, lh = self._last_wh
            self._typing = True
            if which == "w" and lw:
                h = rf.even(w * lh / lw)
                self.h_var.set(str(h))
            elif which == "h" and lh:
                w = rf.even(h * lw / lh)
                self.w_var.set(str(w))
            self._typing = False
        self._last_wh = (w, h)
        self.state["custom_w"], self.state["custom_h"] = w, h
        self.refresh()

    def swap_size(self):
        w, h = self.state["custom_w"], self.state["custom_h"]
        self._typing = True
        self.w_var.set(str(h))
        self.h_var.set(str(w))
        self._typing = False
        self._last_wh = (h, w)
        self.state["custom_w"], self.state["custom_h"] = h, w
        self.refresh()

    def original_size(self):
        w, h = self.app.size or (1920, 1080)
        self._typing = True
        self.w_var.set(str(w))
        self.h_var.set(str(h))
        self._typing = False
        self._last_wh = (w, h)
        self.state.update({"custom_w": w, "custom_h": h, "ratio": "original", "resolution": "original",
                           "destinations": ["original"]})
        self.rebuild()

    def build_quality(self, b):
        grid = theme.paint(tk.Frame(b), bg="surface")
        grid.pack(fill="x")
        self.quality_cards = []
        for index, q in enumerate(me.QUALITIES):
            card = QualityCard(grid, self, q)
            card.grid(row=index // 3, column=index % 3, padx=(0, S(self.root, 8)), pady=S(self.root, 4), sticky="w")
            self.quality_cards.append(card)
        self.custom_box = theme.paint(tk.Frame(b), bg="surface")
        line = self.row(self.custom_box, "Débit vidéo (Mb/s)", "Plus haut = plus de détails et un fichier plus lourd.")
        var = tk.DoubleVar(value=self.state["bitrate_mbps"])
        ui.Slider(line, 0.5, 80, var, command=lambda v: self.set("bitrate_mbps", round(v, 1)), length=240, bg="surface",
                  step=0.5).pack(side="right")
        line = self.row(self.custom_box, "Qualité constante (CRF)", "0 = sans perte, 51 = très compressé (si le codec le permet).")
        var2 = tk.DoubleVar(value=self.state["crf"])
        ui.Slider(line, 0, 51, var2, command=lambda v: self.set("crf", int(v)), length=240, bg="surface", step=1).pack(side="right")
        right = self.row(b, "Moteur d'encodage", "Automatique choisit la carte graphique si elle accepte le format, sinon le processeur.")
        self.engine_select = self.select(right, "engine", [(k, v) for k, v in me.ENGINES.items() if k != "mf"], 260,
                                         title="Moteur d'encodage")
        self.engine_hint = theme.paint(WrapLabel(b, font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 640)),
                                       bg="surface", fg="muted")
        self.engine_hint.pack(fill="x")
        right = self.row(b, "Images par seconde")
        self.select(right, "fps", FPS_CHOICES, 200, title="Images par seconde")

    def build_subtitles(self, b):
        right = self.row(b, "Style des sous-titres", "Les styles se règlent dans « Aperçu de la traduction ».")
        self.select(right, "style", [(n, n) for n in ev.load_styles()], 240, self.update_preview, title="Style")
        right = self.row(b, "Texte affiché")
        self.select(right, "subs_lang", SUBS_LANG, 300, title="Texte des sous-titres")
        import polyglot_video as pv
        target = pv.TARGETS[self.app.target.current()][1]
        theme.paint(tk.Label(b, text="Exporter aussi dans d'autres langues", font=font("label"), anchor="w"),
                    bg="surface", fg="text").pack(fill="x", pady=(S(self.root, 8), 0))
        theme.paint(tk.Label(b, text="GUELAGLOU traduit les phrases au moment de l'export (sous-titres, transcription et vidéo).",
                             font=font("small"), anchor="w"), bg="surface", fg="muted").pack(fill="x")
        common = [c for c in ("en", "fr", "es", "de", "pt", "ar", "zh", "it", "ru") if c != target]
        others = sorted({code for _, code in pv.TARGETS if code and code != target and code not in common},
                        key=lambda c: pv.LANG_NAMES.get(c, c))
        self.chips(b, "extra_languages", [(c, pv.LANG_NAMES.get(c, c).capitalize()) for c in common],
                   more=[(c, pv.LANG_NAMES.get(c, c).capitalize()) for c in others])

    def build_audio(self, b):
        theme.paint(WrapLabel(b, text="Le doublage et la façon de mélanger les voix se choisissent dans « Contenu » "
                                     "(ex. « Vidéo traduite avec doublage »).", font=font("small"), anchor="w",
                             justify="left", wraplength=S(self.root, 640)), bg="surface", fg="muted").pack(fill="x")
        # Phase 1 : voix d'homme ou de femme pour le doublage (reglage commun : moteur-local/voix_genre.py).
        import voix_genre
        right = self.row(b, "Voix du doublage", "Commune à tout GUELAGLOU (doublage, voix en direct, extension).")
        ui.Select(right, list(voix_genre.GENRES.items()), voix_genre.genre(), bg="surface", width=S(self.root, 200),
                  title="Voix du doublage", command=self.voice_genre_changed).pack(side="right")
        self.voice_info = tk.StringVar(value=self.voice_text())
        theme.paint(WrapLabel(b, textvariable=self.voice_info, font=font("small"), anchor="w", justify="left",
                             wraplength=S(self.root, 640)), bg="surface", fg="muted").pack(fill="x")
        # Phase 2 : « Remplacer la voix, garder la musique » demande Demucs (separation_voix.py).
        try:
            import separation_voix
            ready = separation_voix.installed()
        except Exception:
            ready = False
        theme.paint(WrapLabel(b, text=("Séparation voix / musique installée : choisissez « Vidéo traduite avec doublage, "
                                      "musique gardée » dans « Contenu »." if ready else
                                      "Pour garder la musique sous le doublage, installez la séparation des voix : "
                                      "moteur-local\\INSTALLER_SEPARATION_VOIX.cmd."),
                             font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 640)),
                    bg="surface", fg="muted").pack(fill="x", pady=(S(self.root, 4), 0))
        right = self.row(b, "Débit audio")
        self.select(right, "audio_bitrate", AUDIO_BITRATES, 200, title="Débit audio")
        right = self.row(b, "Fréquence d'échantillonnage")
        self.select(right, "sample_rate", SAMPLE_RATES, 260, title="Fréquence")
        right = self.row(b, "Canaux")
        self.select(right, "channels", [(2, "Stéréo"), (1, "Mono")], 200, title="Canaux")

    def voice_text(self):
        """Voix qui lira le doublage dans la langue de traduction (genre demande, ou l'autre s'il manque)."""
        try:
            import doublage
            import polyglot_video as pv
            target = pv.TARGETS[self.app.target.current()][1]
            return "Voix utilisée : " + doublage.Voices().describe(target)
        except Exception:
            return ""

    def voice_genre_changed(self, value):
        import voix_genre
        voix_genre.set_genre(value)
        self.voice_info.set(self.voice_text())
        try:
            self.app.voice_genre_changed()          # la voix en direct de la fenetre principale suit le meme choix
        except Exception:
            pass

    def build_advanced(self, b):
        right = self.row(b, "Ouvrir le dossier après l'export")
        self.toggle(right, "open_folder")
        prefs = load_json(PREFS, {})
        right = self.row(b, "Animation de confettis", "Dans la fenêtre de réussite.")
        var = tk.BooleanVar(value=prefs.get("confettis", True))
        ui.Toggle(right, var, command=lambda: self.save_pref("confettis", var.get()), bg="surface").pack(side="right")
        right = self.row(b, "Ce que GUELAGLOU vérifie", "Chaque fichier est relu après l'écriture (images, son, document) avant "
                                                   "d'être annoncé comme réussi. Le fichier d'origine n'est jamais modifié.")

    def build_location(self, b):
        right = self.row(b, "Dossier", None)
        ui.Button(right, "Parcourir", "folder", self.browse, size="sm", bg="surface").pack(side="right")
        self.folder_label = theme.paint(WrapLabel(b, font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 640)),
                                        bg="surface", fg="text")
        self.folder_label.pack(fill="x")
        right = self.row(b, "Nom de base des fichiers", "Ex. Ma_video → Ma_video_TikTok_1080p.mp4")
        self.base_var = tk.StringVar(value=self.state.get("base") or safe_name(Path(self.app.video).stem))
        ttk.Entry(right, textvariable=self.base_var, width=30).pack(side="right")
        self.base_var.trace_add("write", lambda *a: (self.state.__setitem__("base", self.base_var.get()), self.refresh()))
        line = theme.paint(tk.Frame(b), bg="surface")
        line.pack(fill="x", pady=(S(self.root, 6), 0))
        ui.Button(line, "Utiliser comme dossier par défaut", "star", self.set_default_folder, size="sm", bg="surface").pack(side="left")

    def browse(self):
        path = filedialog.askdirectory(parent=self.win, title="Choisir le dossier d'enregistrement",
                                       initialdir=self.state["folder"])
        if path:
            self.set("folder", path)

    def set_default_folder(self):
        self.save_pref("dossier_defaut", self.state["folder"])
        ui.toast(self.win, "Dossier par défaut enregistré.")

    def save_pref(self, key, value):
        prefs = load_json(PREFS, {})
        prefs[key] = value
        save_json(PREFS, prefs)

    # ---- profils
    def profiles_menu(self):
        profiles = load_json(PROFILES, {})
        options = [("__save", "Enregistrer les réglages actuels comme profil…", "save")]
        options += [(f"load:{n}", f"Utiliser « {n} »", "layers") for n in profiles]
        options += [(f"del:{n}", f"Supprimer « {n} »", "trash") for n in profiles]

        def chosen(value):
            if value == "__save":
                name = ui.ask_text(self.win, "Nouveau profil d'exportation", "Nom du profil (ex. « TikTok + YouTube ») :")
                if name:
                    profiles[name] = {k: v for k, v in self.state.items() if k not in ("folder", "base")}
                    save_json(PROFILES, profiles)
                    ui.toast(self.win, f"Profil « {name} » enregistré.")
            elif value.startswith("load:"):
                self.state.update(profiles[value[5:]])
                self.rebuild()
                ui.toast(self.win, f"Profil « {value[5:]} » appliqué.")
            elif value.startswith("del:"):
                profiles.pop(value[4:], None)
                save_json(PROFILES, profiles)
                ui.toast(self.win, "Profil supprimé.", "info")
        ui.Dropdown(self.profile_button, options, None, chosen, title="Profils d'exportation")

    def reset_state(self):
        folder = self.state["folder"]
        self.state = dict(DEFAULT_STATE)
        self.state["folder"] = folder
        self.rebuild()

    def rebuild(self):
        for child in self.win.winfo_children():
            child.destroy()
        self.build()
        self.refresh()
        self.update_preview()

    # ---- calculs
    def jobs(self):
        return make_jobs(self.app, self.state, self.state["folder"], safe_name(self.base_var.get() if hasattr(self, "base_var") else "x"))

    def refresh(self):
        if not hasattr(self, "summary"):
            return
        self.state["range_start"] = self.range_a.get() if hasattr(self, "range_a") else ""
        self.state["range_end"] = self.range_b.get() if hasattr(self, "range_b") else ""
        try:
            self.codec_select.set_values([(c, me.VIDEO_CODECS[c]) for c in me.CONTAINER_CODECS.get(self.state["format"], ["h264"])],
                                         self.state["codec"] if self.state["codec"] in me.CONTAINER_CODECS.get(self.state["format"], [])
                                         else None)
            self.state["codec"] = self.codec_select.get()
            self.codec_select.set_enabled(me.CONTENTS[self.state["content"]][1] in ("video", "bundle") and self.state["format"] != "gif")
        except Exception:
            pass
        self._jobs = None
        self._jobs = self.jobs()
        for card in getattr(self, "quality_cards", []):
            card.draw()
        if self.state["quality"] == "custom":
            self.custom_box.pack(fill="x", after=self.quality_cards[0].master)
        elif hasattr(self, "custom_box"):
            self.custom_box.pack_forget()
        self.folder_label.configure(text=self.state["folder"])
        jobs = self._jobs
        total_size = total_time = 0
        lines, warnings = [], []
        upscaled = 0
        src_w, src_h = self.app.size or (0, 0)
        for job in jobs:
            size, seconds = estimate_job(job, self.app.duration)
            total_size += size
            total_time += seconds
            name = Path(job["destination"]).name
            if job["kind"] == "video":
                w, h = job["size"]
                ok, how = me.CAPS.check(job["codec"], job["engine"], w, h) if job["format"] != "gif" else (True, "Pillow")
                detail = f"{w} × {h} · {rf.describe_ratio(w, h)} · {me.VIDEO_CODECS.get(job['codec'], job['codec'])} · {how}"
                if not ok:
                    warnings.append(f"{name} : {how}. GUELAGLOU utilisera un autre encodeur.")
                if src_w and max(w, h) > max(src_w, src_h) * 1.05:
                    upscaled += 1
            else:
                detail = me.FORMATS[job["format"]][3]
            lines.append(f"• {name}\n   {detail} · ≈ {human_size(size)}")
        if upscaled:
            warnings.insert(0, f"{upscaled} vidéo{'s' if upscaled > 1 else ''} plus grande{'s' if upscaled > 1 else ''} que la source "
                               f"({src_w} × {src_h}) : l'agrandissement ne recrée pas les détails absents.")
        quality = me.QUALITY_INDEX[self.state["quality"]][1]
        fps = dict(FPS_CHOICES).get(self.state["fps"], "Fréquence d'origine")
        header = (f"{len(jobs)} fichier{'s' if len(jobs) > 1 else ''} · ≈ {human_size(total_size)} · ≈ {human_time(total_time)}\n"
                  f"Qualité : {quality} · {fps} · audio {self.state['audio_bitrate'] // 1000} kb/s "
                  f"{'stéréo' if self.state['channels'] == 2 else 'mono'}\n")
        self.summary.configure(text=header + "\n".join(lines[:9]) + (f"\n… et {len(lines) - 9} autres" if len(lines) > 9 else ""))
        try:
            free = shutil.disk_usage(self.state["folder"]).free
            if total_size > free * 0.95:
                warnings.append(f"Espace disque insuffisant : {human_size(free)} libres pour ≈ {human_size(total_size)}.")
        except OSError:
            warnings.append("Dossier d'enregistrement introuvable.")
        if self.state["quality"] == "lossless" and self.state["format"] != "mkv" and me.CONTENTS[self.state["content"]][1] == "video":
            warnings.append("« Sans perte » utilise le codec FFV1 : choisissez le format MKV.")
        if self.state["range_on"]:
            a = parse_clock(self.state["range_start"])
            if a is not None and a >= (self.app.duration or 0) - 0.5:
                warnings.append(f"Le début de l'extrait ({self.state['range_start']}) dépasse la durée de la vidéo "
                                f"({vui_clock(self.app.duration)}) : corrigez « Extrait seulement ».")
        if self.state["format"] == "gif":
            warnings.append("GIF : sans son, 60 secondes au plus, 960 px au plus.")
        if self.state["content"] == "video_piste_st" and self.state["format"] in ("mp4", "mov", "avi"):
            warnings.append("Piste de sous-titres désactivable : MKV ou WebM conseillés (sinon fichier .srt à côté).")
        self.warning.configure(text="\n".join(warnings[:4]))
        self.export_button.set_text(f"Exporter {len(jobs)} fichier{'s' if len(jobs) > 1 else ''}")
        self.top_export_button.set_text(f"Exporter ({len(jobs)})")
        hint = []
        for codec in ("h264", "hevc", "av1", "vp9"):
            engines = me.CAPS.engines_for(codec)
            hint.append(f"{me.VIDEO_CODECS[codec]} : " + (", ".join(me.ENGINES.get(e, e) for e in engines if e != "mf") or "indisponible"))
        self.engine_hint.configure(text=("Sur cet ordinateur — " + " ; ".join(hint) + ". Intel Quick Sync : pas de puce Intel détectée."
                                         if me.CAPS.ready else "Détection des moteurs d'encodage en cours…"))
        for card in getattr(self, "dest_cards", {}).values():
            card.draw()
        self.schedule_preview()

    def schedule_preview(self):
        if self._preview_job:
            try:
                self.win.after_cancel(self._preview_job)
            except Exception:
                pass
        self._preview_job = self.win.after(220, self.update_preview)

    # ---- zoom et deplacement dans l'apercu
    def _preview_geometry(self):
        """(source w, h, sortie w, h) de la premiere video exportee, ou None."""
        if not self.app.size:
            return None
        jobs = [j for j in (getattr(self, "_jobs", None) or self.jobs()) if j["kind"] == "video"]
        if not jobs:
            return None
        return self.app.size[0], self.app.size[1], jobs[0]["size"][0], jobs[0]["size"][1]

    def fit_zoom(self):
        g = self._preview_geometry()
        if not g:
            return 1.0
        sw, sh, ow, oh = g
        return min(ow / sw, oh / sh) / max(ow / sw, oh / sh)

    def _go_manual(self):
        """Passe en recadrage manuel en partant de ce que l'on voit (ajuste ou rempli)."""
        if self.state["framing"] != "manual":
            self.state["zoom"] = self.fit_zoom() if self.state["framing"] in ("fit", "blur", "color", "gradient") else 1.0
            self.state["pos_x"] = self.state["pos_y"] = 0.0
            if self.state["framing"] in ("color", "gradient"):
                self.state["manual_bg"] = self.state["framing"]
            self.state["framing"] = "manual"
            self.manual_bg_var.set(self.state["manual_bg"])
            self.framing_select.set("manual")             # sans reconstruire la fenetre (le glisser continue)
            self.refresh_framing()

    def sync_manual(self):
        for key, var in getattr(self, "manual_vars", {}).items():
            try:
                var.set(self.state[key])
            except Exception:
                pass
        if hasattr(self, "zoom_label"):
            if self.state["framing"] == "manual":
                self.zoom_label.configure(text=f"{self.state['zoom'] / max(0.01, self.fit_zoom()) * 100:.0f} %")
            else:
                self.zoom_label.configure(text="—")

    def zoom_by(self, factor):
        self._go_manual()
        low = min(0.2, self.fit_zoom() * 0.6)
        self.state["zoom"] = round(max(low, min(4.0, self.state["zoom"] * factor)), 4)
        self.after_zoom()

    def zoom_preset(self, which):
        if which == "reset":
            self.state.update({"framing": "fit", "zoom": 1.0, "pos_x": 0.0, "pos_y": 0.0})
            self.framing_select.set("fit")
            self.refresh_framing()
            self.after_zoom()
            return
        self._go_manual()
        self.state["zoom"] = round(self.fit_zoom(), 4) if which == "fit" else 1.0
        self.state["pos_x"] = self.state["pos_y"] = 0.0
        self.after_zoom()

    def after_zoom(self):
        self._jobs = self.jobs()
        self.sync_manual()
        self.update_preview()
        self.schedule_summary()

    def schedule_summary(self):
        if getattr(self, "_summary_job", None):
            self.win.after_cancel(self._summary_job)
        self._summary_job = self.win.after(400, lambda: (setattr(self, "_summary_job", None), self.refresh()))

    def wheel_zoom(self, event):
        self.zoom_by(1.1 if event.delta > 0 else 1 / 1.1)

    def drag_start(self, event):
        self._drag = (event.x, event.y)
        self._go_manual()

    def drag_move(self, event):
        if not getattr(self, "_drag", None):
            return
        g = self._preview_geometry()
        shown = getattr(self, "_shown_scale", None)        # pixels de l'apercu par pixel de la sortie
        if not g or not shown:
            return
        dx, dy = event.x - self._drag[0], event.y - self._drag[1]
        self._drag = (event.x, event.y)
        sw, sh, ow, oh = g
        dx, dy = dx / shown, dy / shown                    # en pixels de la sortie
        zoom = self.state["zoom"]
        scale = max(ow / sw, oh / sh) * zoom               # pixels de sortie par pixel source
        if zoom >= 1.0:
            # l'image suit la souris : le cadre se deplace dans l'autre sens
            free_x, free_y = sw - ow / scale, sh - oh / scale
            if free_x > 1:
                self.state["pos_x"] = max(-1.0, min(1.0, self.state["pos_x"] - 2 * (dx / scale) / free_x))
            if free_y > 1:
                self.state["pos_y"] = max(-1.0, min(1.0, self.state["pos_y"] - 2 * (dy / scale) / free_y))
        else:
            free_x, free_y = ow - sw * scale, oh - sh * scale
            if abs(free_x) > 1:
                self.state["pos_x"] = max(-1.0, min(1.0, self.state["pos_x"] + 2 * dx / free_x))
            if abs(free_y) > 1:
                self.state["pos_y"] = max(-1.0, min(1.0, self.state["pos_y"] + 2 * dy / free_y))
        now = time.monotonic()
        if now - getattr(self, "_last_drag_draw", 0) > 0.05:  # 20 images/s au plus pendant le glisser
            self._last_drag_draw = now
            self._jobs = self.jobs()
            self.sync_manual()
            self.update_preview()

    def update_preview(self):
        """Apercu du rendu : meme cadrage, memes sous-titres que l'export (rendu_format + export_video)."""
        self._preview_job = None
        if not hasattr(self, "preview"):
            return
        t = theme.current()
        c = self.preview
        c.delete("all")
        pw, ph = S(self.root, 390), S(self.root, 300)
        self.sync_manual()
        if self.frame is None:
            c.create_text(pw / 2, ph / 2, text="Aperçu en préparation…" if self.app.size else "Fichier audio : pas d'image",
                          fill=t["muted"], font=font("small"))
            return
        jobs = [j for j in (getattr(self, "_jobs", None) or self.jobs()) if j["kind"] == "video"]
        if not jobs:
            c.create_text(pw / 2, ph / 2, text="Pas de vidéo dans cette exportation", fill=t["muted"], font=font("small"))
            return
        job = jobs[0]
        from PIL import Image, ImageTk
        W, H = job["size"]
        k = min(1.0, 640 / max(W, H))                      # calcul a taille reduite (rapide), memes proportions
        w, h = rf.even(W * k), rf.even(H * k)
        src = self.frame
        framing = dict(job["framing"])
        mode = framing.pop("mode")
        if mode == "smart":
            mode, framing = "fill", {}
        framer = rf.Framer(src.shape[1], src.shape[0], w, h, mode, framing)
        image = framer.apply(src)
        if job.get("subs") == "burn":
            style = dict(job["style"])
            if job.get("subs_lang") == "bilingual":
                style["layout"] = "bilingue"
            safe = rf.SAFE_ZONES.get(job["safe"]) if job.get("safe") else None
            content = framer.content_box() if mode in ("fit", "blur", "color", "gradient") else None
            style, margins = rf.text_layout(ev.full_style(style), w, h, safe, job.get("auto_text", True), content)
            items = job["items"] if job.get("subs_lang") != "original" else \
                [dict(i, translation=i.get("original", i["translation"])) for i in job["items"]]
            cues = ev.build_cues(items, style, w, h, job["target"], job["language"])
            renderer = ev.SubtitleRenderer(style, w, h, job["target"], job["language"], margins)
            position = getattr(self, "frame_time", 1.0)
            index = ev.cue_at(cues, position)
            if index is None and cues:
                index = min(range(len(cues)), key=lambda i: abs(cues[i]["start"] - position))
            if index is not None:
                cue = cues[index]
                image = renderer.compose(image.copy(), cue, (cue["start"] + cue["end"]) / 2)
            if safe:
                pil = Image.fromarray(image)
                from PIL import ImageDraw
                d = ImageDraw.Draw(pil)
                d.rectangle([w * safe[2], h * safe[0], w * (1 - safe[3]), h * (1 - safe[1])], outline=(251, 191, 36))
                image = pil
        pil = image if isinstance(image, Image.Image) else Image.fromarray(image)
        scale = min(pw / w, ph / h)
        self._shown_scale = scale * w / W                  # pixels de l'apercu par pixel de la vraie sortie
        pil = pil.resize((max(2, int(w * scale)), max(2, int(h * scale))), Image.BILINEAR)
        self._preview_img = ImageTk.PhotoImage(pil)
        c.create_image(pw / 2, ph / 2, image=self._preview_img)
        c.create_text(pw - 6, ph - 6, anchor="se", text=f"{W} × {H}", fill="#FFFFFF", font=font("tiny"))

    # ---- lancement
    def start(self):
        jobs = self.jobs()
        if not jobs:
            ui.message(self.win, "info", "Rien à exporter", "Choisissez au moins un contenu ou un format.")
            return
        prefs = load_json(PREFS, {})
        prefs["derniers"] = {k: v for k, v in self.state.items() if k != "base"}
        save_json(PREFS, prefs)
        dialog = SaveDialog(self.win, self, jobs)
        result = dialog.show()
        if not result:
            return
        jobs = result
        self.close()
        ProgressModal(self.app, jobs, self.state["open_folder"]).run()

    # ---- previsualisation de l'export (court extrait reel, lu dans le lecteur de Windows)
    def preview_export(self):
        if self._trial is not None:                      # deuxieme clic : on annule
            self._trial["cancel"].set()
            return
        jobs = [j for j in self.jobs() if j["kind"] in ("video", "audio")]
        if not jobs:
            ui.message(self.win, "info", "Rien à prévisualiser",
                       "La prévisualisation montre une vidéo ou un son. Pour les sous-titres et la transcription, "
                       "l'aperçu au-dessus montre déjà le rendu.")
            return
        job = dict(jobs[0])
        length = float(self.trial_length.get() or 20)
        chosen = job.get("range")
        if chosen and chosen[0] < self.app.duration - 0.5:
            start, limit = chosen[0], min(chosen[1], self.app.duration)
        else:
            start = self.app.audio.position() if self.app.audio else 0.0
            limit = self.app.duration
            if limit - start < 3:
                start = max(0.0, limit - length)
        end = min(start + length, limit)
        job["range"] = (start, end)
        folder = Path(tempfile.gettempdir()) / "GUELAGLOU-apercu"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("apercu-*"):
            try:
                old.unlink()                             # anciens extraits (sauf celui encore ouvert dans un lecteur)
            except OSError:
                pass
        extension = me.FORMATS[job["format"]][2] if job["format"] in me.FORMATS else ".mp4"
        job["destination"] = str(folder / f"apercu-{int(time.time())}{extension}")
        state = {"cancel": threading.Event(), "events": queue.Queue()}
        self._trial = state
        self.trial_button.set_text("Annuler", icon_name="x")
        self.trial_label.configure(text="Préparation de l'extrait…")

        def work():
            events = state["events"]
            try:
                if str(job["video"]).lower().endswith(".lien"):
                    import source_lien
                    events.put(("step", "Réception du passage en ligne", 0.0))
                    job["video"] = str(source_lien.clip_copy(job["video"], start, end, cancel=state["cancel"],
                                                             progress=lambda f: events.put(("step", "Réception du passage en ligne", f))))
                names = {"prepare": "Préparation", "translate": "Traduction", "dub": "Doublage", "voice": "Doublage",
                         "subs": "Sous-titres"}
                result = me.run_job(job, lambda step, f, info: events.put(("step", names.get(step, "Fabrication"), f)),
                                    state["cancel"])
                events.put(("done", result, None))
            except me.Cancelled:
                events.put(("cancel", None, None))
            except InterruptedError:
                events.put(("cancel", None, None))
            except Exception as error:
                import traceback
                events.put(("fail", str(error) or error.__class__.__name__, traceback.format_exc()))
        threading.Thread(target=work, daemon=True).start()
        self.win.after(150, self._trial_poll)

    def _trial_poll(self):
        state = self._trial
        if state is None:
            return
        try:
            while True:
                kind, a, b = state["events"].get_nowait()
                if kind == "step":
                    self.trial_label.configure(text=f"{a}… {int(max(0, min(1, b)) * 100)} %")
                    continue
                self._trial = None
                self.trial_button.set_text("Prévisualiser", icon_name="play")
                if kind == "done":
                    path = Path((a or {}).get("path") or (a or {}).get("chemin") or "")
                    if not path.is_file():
                        found = sorted(Path(tempfile.gettempdir(), "GUELAGLOU-apercu").glob("apercu-*"),
                                       key=lambda f: f.stat().st_mtime)
                        path = found[-1] if found else path
                    self.trial_label.configure(text="Extrait prêt : il s'ouvre dans votre lecteur vidéo. "
                                                    "Si le rendu vous plaît, cliquez sur « Exporter ».")
                    self._trial_file = path
                    try:
                        os.startfile(str(path))
                    except Exception as error:
                        ui.message(self.win, "error", "Lecture impossible", "L'extrait n'a pas pu être ouvert.",
                                   details=f"{path}\n{error}")
                elif kind == "cancel":
                    self.trial_label.configure(text="Prévisualisation annulée.")
                else:
                    self.trial_label.configure(text="La prévisualisation n'a pas abouti.")
                    ui.message(self.win, "error", "Prévisualisation impossible",
                               "L'extrait n'a pas pu être fabriqué.", details=f"{a}\n\n{b}")
                return
        except queue.Empty:
            pass
        try:
            self.win.after(150, self._trial_poll)
        except tk.TclError:
            pass

    def close(self):
        if self._trial is not None:
            self._trial["cancel"].set()
        ExportCenter._open = None
        try:
            self.win.destroy()
        except Exception:
            pass


def vui_clock(seconds):
    s = int(max(0, seconds or 0))
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


# ------------------------------------------------------------------ cartes selectionnables

class _SelectCard(tk.Canvas):
    W, H = 170, 96

    def __init__(self, master, center):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2")
        self.center = center
        self._hover = 0.0
        self.bind("<Enter>", lambda e: self._set(1.0))
        self.bind("<Leave>", lambda e: self._set(0.0))
        self.bind("<Button-1>", lambda e: self.click())
        self.draw()

    def _set(self, v):
        self._hover = v
        self.draw()

    def frame(self, selected):
        t = theme.current()
        w, h = S(self, self.W), S(self, self.H)
        self.configure(width=w, height=h, bg=t["surface"])
        self.delete("all")
        fill = theme.mix(t["surface"], t["accent"], 0.10 if selected else 0.04 * self._hover)
        border = t["accent"] if selected else theme.mix(t["border"], t["accent"], 0.5 * self._hover)
        self._bg = ui.rounded(w - 2, h - 2, S(self, 12), fill, border, 2 if selected else 1, bg=t["surface"])
        self.create_image(1, 1, image=self._bg, anchor="nw")
        if selected:
            r = S(self, 9)
            self._ck = ui.rounded(2 * r, 2 * r, r, t["accent"], bg=None)
            self.create_image(w - S(self, 10) - 2 * r, S(self, 8), image=self._ck, anchor="nw")
            self._cki = ui.icon("check", S(self, 12), t["accent_text"])
            self.create_image(w - S(self, 10) - r, S(self, 8) + r, image=self._cki)
        return t, w, h


class DestinationCard(_SelectCard):
    W, H = 160, 92

    def __init__(self, master, center, entry):
        self.entry = entry
        super().__init__(master, center)

    def click(self):
        self.center.toggle_destination(self.entry[0])

    def draw(self):
        dest_id, label, w0, h0, icon_name, _safe = self.entry
        selected = dest_id in self.center.state["destinations"]
        t, w, h = self.frame(selected)
        # petite representation des proportions
        if dest_id == "original":
            w0, h0 = self.center.app.size or (16, 9)
        elif dest_id == "custom":
            w0, h0 = self.center.state["custom_w"], self.center.state["custom_h"]
        box = S(self, 30)
        k = box / max(w0, h0, 1)
        rw, rh = max(6, w0 * k), max(6, h0 * k)
        x0, y0 = S(self, 14), S(self, 14)
        self.create_rectangle(x0 + (box - rw) / 2, y0 + (box - rh) / 2, x0 + (box + rw) / 2, y0 + (box + rh) / 2,
                              outline=t["accent"], width=2)
        self.create_text(S(self, 14), S(self, 56), text=label, anchor="w", font=font("small"), fill=t["text"],
                         width=w - S(self, 20))
        size = "taille d'origine" if dest_id == "original" else ("libre" if dest_id == "custom" else
                                                                 f"{w0} × {h0} · {rf.describe_ratio(w0, h0)}")
        self.create_text(S(self, 14), S(self, 76), text=size, anchor="w", font=font("tiny"), fill=t["muted"])


class FormatCard(_SelectCard):
    W, H = 200, 84

    def __init__(self, master, center, fmt):
        self.fmt = fmt
        super().__init__(master, center)

    def click(self):
        self.center.choose_format(self.fmt)

    def draw(self):
        label, kind, ext, description = me.FORMATS[self.fmt]
        t, w, h = self.frame(self.fmt == self.center.state["format"])
        icon_name = {"video": "film", "audio": "music", "subtitles": "captions", "transcript": "file-text"}[kind]
        self._ic = ui.icon(icon_name, S(self, 20), t["accent"])
        self.create_image(S(self, 14), S(self, 22), image=self._ic, anchor="w")
        self.create_text(S(self, 42), S(self, 22), text=label, anchor="w", font=font("card"), fill=t["text"])
        self.create_text(S(self, 14), S(self, 56), text=description, anchor="w", font=font("tiny"), fill=t["muted"],
                         width=w - S(self, 24))


class QualityCard(_SelectCard):
    W, H = 168, 118

    def __init__(self, master, center, quality):
        self.quality = quality
        super().__init__(master, center)

    def click(self):
        self.center.set("quality", self.quality[0])

    def draw(self):
        key, label, description, _bpp, _cq = self.quality
        t, w, h = self.frame(key == self.center.state["quality"])
        self.create_text(S(self, 12), S(self, 18), text=label, anchor="w", font=font("label"), fill=t["text"])
        self.create_text(S(self, 12), S(self, 46), text=description, anchor="w", font=font("tiny"), fill=t["muted"],
                         width=w - S(self, 20))
        try:
            jobs = [j for j in (getattr(self.center, "_jobs", None) or self.center.jobs()) if j["kind"] == "video"]
            if jobs:
                job = dict(jobs[0], quality=key)
                if key == "lossless":
                    job["codec"] = "ffv1"
                size, _ = estimate_job(job, self.center.app.duration)
                self.create_text(S(self, 12), h - S(self, 16), text=f"≈ {human_size(size)}", anchor="w", font=font("small"),
                                 fill=t["accent"])
        except Exception:
            pass
        if key == self.center.recommended():
            self._badge = ui.rounded(S(self, 86), S(self, 18), S(self, 9), theme.mix(t["success"], t["surface"], 0.8), bg=None)
            self.create_image(w - S(self, 8), h - S(self, 8), image=self._badge, anchor="se")
            self.create_text(w - S(self, 8) - S(self, 43), h - S(self, 17), text="Recommandé", font=font("tiny"),
                             fill=theme.readable(t["success"], theme.mix(t["success"], t["surface"], 0.8), 4.5))


def _recommended(self):
    """Niveau conseille selon la destination : reseaux sociaux -> Standard ; 4K et plus -> Tres haute ; sinon Haute."""
    dests = self.state["destinations"]
    if getattr(self.app, "capacity", {}).get("niveau") == "modeste":
        return "standard"                         # petit ordinateur : export plus rapide et plus leger
    social = {"tiktok", "reels", "ig_story", "ig_post", "fb_reels", "fb_story", "fb_post", "shorts", "whatsapp", "snapchat"}
    if dests and all(d in social for d in dests):
        return "standard"
    try:
        jobs = [j for j in (getattr(self, "_jobs", None) or self.jobs()) if j["kind"] == "video"]
        if jobs and min(jobs[0]["size"]) >= 2000:
            return "very_high"
    except Exception:
        pass
    return "high"


ExportCenter.recommended = _recommended


# ------------------------------------------------------------------ « Enregistrer votre creation »

class SaveDialog:
    """Confirme le dossier, les noms et l'espace disque ; regle les fichiers qui existent deja."""

    def __init__(self, parent, center, jobs):
        self.parent, self.center, self.jobs = parent, center, jobs

    def show(self):
        t = theme.current()
        root = self.parent
        modal = ui.Modal(root, width=640)
        b = modal.body
        tk.Label(b, text="Enregistrer votre création", font=font("section"), bg=t["surface"], fg=t["text"], anchor="w").pack(fill="x")
        folder = Path(self.center.state["folder"])
        tk.Label(b, text=str(folder), font=font("small"), bg=t["surface"], fg=t["muted"], anchor="w", justify="left",
                 wraplength=S(root, 580)).pack(fill="x", pady=(S(root, 4), S(root, 8)))
        total = sum(estimate_job(j, self.center.app.duration)[0] for j in self.jobs)
        status, ok = [], True
        try:
            folder.mkdir(parents=True, exist_ok=True)
            probe = folder / f".glou-ecriture-{os.getpid()}.tmp"
            probe.write_bytes(b"ok")
            probe.unlink()
            status.append("✓ Le dossier accepte l'écriture.")
        except OSError as error:
            ok = False
            status.append(f"✗ Impossible d'écrire dans ce dossier ({error.strerror or error}).")
        try:
            free = shutil.disk_usage(folder).free
            enough = free > total * 1.05
            ok = ok and enough
            status.append(("✓" if enough else "✗") + f" Espace libre : {human_size(free)} — taille estimée : ≈ {human_size(total)}.")
        except OSError:
            pass
        existing = [j for j in self.jobs if Path(j["destination"]).exists()]
        if existing:
            status.append(f"⚠ {len(existing)} fichier{'s' if len(existing) > 1 else ''} existe{'nt' if len(existing) > 1 else ''} déjà.")
        tk.Label(b, text="\n".join(status), font=font("small"), bg=t["surface"], fg=t["text"] if ok else t["danger"],
                 anchor="w", justify="left").pack(fill="x")
        box = tk.Text(b, height=min(8, len(self.jobs) + 1), wrap="none", font=font("mono"), relief="flat", bg=t["surface2"],
                      fg=t["text"], padx=S(root, 8), pady=S(root, 6), highlightthickness=0)
        for job in self.jobs:
            mark = "  (existe déjà)" if Path(job["destination"]).exists() else ""
            box.insert("end", Path(job["destination"]).name + mark + "\n")
        box.configure(state="disabled")
        box.pack(fill="x", pady=(S(root, 8), 0))
        choice_var = tk.StringVar(value="garder")
        if existing:
            line = tk.Frame(b, bg=t["surface"])
            line.pack(fill="x", pady=(S(root, 10), 0))
            tk.Label(line, text="Fichiers existants :", font=font("label"), bg=t["surface"], fg=t["text"]).pack(side="left")
            ui.Segmented(line, [("garder", "Conserver les deux", None), ("remplacer", "Remplacer", None),
                                ("renommer", "Renommer", None)], choice_var, bg="surface", size="sm").pack(side="left", padx=(S(root, 10), 0))
        row = tk.Frame(b, bg=t["surface"])
        row.pack(fill="x", pady=(S(root, 18), 0))
        result = {}

        def confirm():
            jobs = [dict(j) for j in self.jobs]
            if existing:
                mode = choice_var.get()
                if mode == "renommer":
                    name = ui.ask_text(modal, "Renommer", "Nouveau nom de base des fichiers :", self.center.base_var.get() + "_2")
                    if not name:
                        return
                    old_base = safe_name(self.center.base_var.get())
                    for job in jobs:
                        p = Path(job["destination"])
                        job["destination"] = str(p.with_name(p.name.replace(old_base, safe_name(name), 1)))
                    mode = "garder"
                if mode == "garder":
                    for job in jobs:
                        p = Path(job["destination"])
                        n = 2
                        while p.exists():
                            p = Path(job["destination"]).with_name(f"{Path(job['destination']).stem} ({n}){p.suffix}")
                            n += 1
                        job["destination"] = str(p)
                elif mode == "remplacer":
                    sure = ui.message(modal, "warning", "Remplacer les fichiers existants ?",
                                      f"{len(existing)} fichier(s) seront remplacés par la nouvelle version. "
                                      "Le fichier vidéo d'origine n'est jamais touché.",
                                      buttons=[("Annuler", "secondary"), ("Remplacer", "danger")])
                    if sure != "Remplacer":
                        return
            source = str(Path(self.center.app.video).resolve()).lower()
            if any(str(Path(j["destination"]).resolve()).lower() == source for j in jobs):
                ui.message(modal, "error", "Nom interdit", "Un fichier exporté porterait le même nom que la vidéo d'origine.")
                return
            result["jobs"] = jobs
            modal.close("ok")

        def other_folder():
            path = filedialog.askdirectory(parent=modal, title="Choisir le dossier", initialdir=str(folder))
            if path:
                self.center.set("folder", path)
                self.jobs = self.center.jobs()
                modal.close("encore")

        def new_folder():
            name = ui.ask_text(modal, "Nouveau dossier", f"Nom du dossier à créer dans {folder.name} :", "Exports GUELAGLOU")
            if name:
                try:
                    (folder / name).mkdir(exist_ok=True)
                    self.center.set("folder", str(folder / name))
                    self.jobs = self.center.jobs()
                    modal.close("encore")
                except OSError as error:
                    ui.message(modal, "error", "Dossier impossible à créer", str(error))
        ui.Button(row, "Enregistrer", "check", confirm, variant="primary", bg="surface").pack(side="right")
        ui.Button(row, "Annuler", None, lambda: modal.close(None), bg="surface").pack(side="right", padx=(0, S(root, 8)))
        ui.Button(row, "Nouveau dossier", "folder-plus", new_folder, bg="surface", size="sm").pack(side="left")
        ui.Button(row, "Changer de dossier", "folder", other_folder, bg="surface", size="sm").pack(side="left", padx=(S(root, 8), 0))
        if not ok:
            row.winfo_children()[0].set_enabled(False)
        answer = modal.show()
        if answer == "encore":
            return SaveDialog(self.parent, self.center, self.jobs).show()
        return result.get("jobs")


# ------------------------------------------------------------------ progression

class ProgressModal:
    """Exporte les sorties une par une dans un fil separe ; la fenetre suit la progression reelle du moteur."""

    def __init__(self, app, jobs, open_folder):
        self.app, self.jobs, self.open_folder = app, jobs, open_folder
        self.root = app.root
        self.events = queue.Queue()
        self.cancel, self.pause = threading.Event(), threading.Event()
        self.results, self.failures = [], []
        self.current = 0
        self.step = None
        self.started = time.monotonic()
        self.job_started = time.monotonic()
        self.fraction = 0.0
        self.info = {}
        self.message_index = 0
        self.minimized = None
        self.done = False

    def predicted_steps(self, job):
        steps = ["prepare"]
        if job.get("translate_to"):
            steps.append("translate")
        if job["kind"] == "video":
            if (job.get("framing") or {}).get("mode") == "smart":
                steps.append("analyse")
            steps.append("format")
            if job.get("subs") == "burn":
                steps.append("subs")
            if str(job.get("audio", "")).startswith("dub"):
                steps.append("dub")
            steps += ["optimise", "encode"]
        elif job["kind"] == "audio":
            if str(job.get("audio", "")).startswith("dub"):
                steps.append("dub")
            steps.append("audio")
        elif job["kind"] == "subtitles":
            steps.append("subs")
        else:
            steps.append("write")
        return steps + ["finalise"]

    def run(self):
        t = theme.current()
        root = self.root
        self.modal = ui.Modal(root, width=620, closable=False)
        b = self.modal.body
        head = tk.Frame(b, bg=t["surface"])
        head.pack(fill="x")
        self.thumb = tk.Label(head, bg=t["surface"])
        self.thumb.pack(side="left")
        self._thumb_img = None
        threading.Thread(target=self._make_thumb, daemon=True).start()
        words = tk.Frame(head, bg=t["surface"])
        words.pack(side="left", fill="x", expand=True, padx=(S(root, 14), 0))
        self.title = tk.Label(words, text="Exportation en cours", font=font("section"), bg=t["surface"], fg=t["text"], anchor="w")
        self.title.pack(fill="x")
        self.message = tk.Label(words, text=MESSAGES[0], font=font("small"), bg=t["surface"], fg=t["muted"], anchor="w",
                                justify="left", wraplength=S(root, 420))
        self.message.pack(fill="x")
        self.percent = tk.Label(b, text="0 %", font=font("number"), bg=t["surface"], fg=t["accent"], anchor="w")
        self.percent.pack(fill="x", pady=(S(root, 10), 0))
        self.bar = tk.Canvas(b, height=S(root, 12), bg=t["surface"], highlightthickness=0, bd=0)
        self.bar.pack(fill="x")
        self.file_label = tk.Label(b, font=font("small"), bg=t["surface"], fg=t["text"], anchor="w", justify="left")
        self.file_label.pack(fill="x", pady=(S(root, 10), S(root, 2)))
        self.file_bar = tk.Canvas(b, height=S(root, 6), bg=t["surface"], highlightthickness=0, bd=0)
        self.file_bar.pack(fill="x")
        self.details = tk.Label(b, font=font("small"), bg=t["surface"], fg=t["muted"], anchor="w", justify="left")
        self.details.pack(fill="x", pady=(S(root, 8), 0))
        self.steps_frame = tk.Frame(b, bg=t["surface"])
        self.steps_frame.pack(fill="x", pady=(S(root, 10), 0))
        row = tk.Frame(b, bg=t["surface"])
        row.pack(fill="x", pady=(S(root, 16), 0))
        self.cancel_button = ui.Button(row, "Annuler", "x", self.ask_cancel, variant="danger", bg="surface")
        self.cancel_button.pack(side="right")
        self.pause_button = ui.Button(row, "Pause", "pause", self.toggle_pause, bg="surface")
        self.pause_button.pack(side="right", padx=(0, S(root, 8)))
        ui.Button(row, "Réduire", "minimize", self.minimize, bg="surface", variant="ghost").pack(side="left")
        self.draw_steps()
        threading.Thread(target=self.worker, daemon=True).start()
        self.modal.after(100, self.poll)
        self.modal.after(4000, self.rotate_message)
        self.modal.show()

    def _make_thumb(self):
        try:
            from PIL import Image, ImageTk
            frame = ev.grab_frame(self.app.video, min(2.0, self.app.duration / 3)) if self.app.size else None
            if frame is not None:
                pil = Image.fromarray(frame)
                pil.thumbnail((S(self.root, 120), S(self.root, 72)))
                self.thumb_pil = pil
                self.root.after(0, self._show_thumb)
        except Exception:
            pass

    def _show_thumb(self):
        from PIL import ImageTk
        try:
            self._thumb_img = ImageTk.PhotoImage(self.thumb_pil)
            self.thumb.configure(image=self._thumb_img)
        except Exception:
            pass

    def worker(self):
        for index, job in enumerate(self.jobs):
            if self.cancel.is_set():
                break
            self.events.put(("start", index, None))

            def progress(step, fraction, info, index=index):
                self.events.put(("progress", index, (step, fraction, dict(info))))
            try:
                result = me.run_job(job, progress, self.cancel, self.pause)
                self.events.put(("ok", index, result))
            except me.Cancelled:
                self.events.put(("cancelled", index, None))
                break
            except Exception as error:
                import traceback
                self.events.put(("fail", index, (str(error) or error.__class__.__name__, traceback.format_exc())))
        self.events.put(("end", None, None))

    def poll(self):
        try:
            while True:
                kind, index, data = self.events.get_nowait()
                if kind == "start":
                    self.current, self.step, self.fraction, self.info = index, None, 0.0, {}
                    self.job_started = time.monotonic()
                    self.draw_steps()
                elif kind == "progress":
                    step, fraction, info = data
                    if step != self.step:
                        self.step = step
                        self.draw_steps()
                    self.fraction = self.estimate_fraction(step, fraction)
                    self.info.update(info)
                elif kind == "ok":
                    self.results.append(data)
                elif kind == "fail":
                    self.failures.append((self.jobs[index], data[0], data[1]))
                elif kind == "cancelled":
                    pass
                elif kind == "end":
                    self.finish()
                    return
        except queue.Empty:
            pass
        self.update_view()
        try:
            self.modal.after(120, self.poll)
        except Exception:
            pass

    def estimate_fraction(self, step, fraction):
        """Progression d'une sortie : chaque etape a un poids (l'encodage pese le plus)."""
        steps = self.predicted_steps(self.jobs[self.current])
        weights = {s: (8 if s in ("encode", "audio") else 3 if s in ("dub", "analyse", "translate") else 0.4) for s in steps}
        total = sum(weights.values())
        done = 0.0
        for s in steps:
            if s == step:
                return min(1.0, (done + weights[s] * fraction) / total)
            done += weights[s]
        return min(1.0, done / total)

    def update_view(self):
        if self.done:
            return
        t = theme.current()
        n = len(self.jobs)
        overall = (len(self.results) + len(self.failures) + self.fraction * (1 if self.current >= len(self.results) + len(self.failures) else 0)) / n
        overall = min(0.999, overall)
        self.percent.configure(text=f"{overall * 100:.0f} %" if not self.pause.is_set() else "En pause")
        self.draw_bar(self.bar, overall, gradient=True)
        self.draw_bar(self.file_bar, self.fraction)
        job = self.jobs[min(self.current, n - 1)]
        self.file_label.configure(text=f"Fichier {min(self.current + 1, n)} sur {n} : {Path(job['destination']).name}")
        elapsed = time.monotonic() - self.started
        remaining = None
        if overall > 0.03:
            remaining = elapsed * (1 - overall) / overall
        if self.info.get("reste") is not None and n == 1:
            remaining = self.info["reste"]
        parts = [f"Écoulé : {human_time(elapsed)}", f"Restant : ≈ {human_time(remaining)}" if remaining is not None else "Restant : calcul…"]
        if self.info.get("vitesse"):
            parts.append(f"Vitesse : {self.info['vitesse']:.1f}× le temps réel")
        if self.info.get("fps"):
            parts.append(f"{self.info['fps']:.0f} images/s")
        if self.info.get("taille"):
            parts.append(f"Taille : {human_size(self.info['taille'])}")
        line2 = []
        if job["kind"] == "video":
            w, h = job["size"]
            line2.append(f"{w} × {h}")
            line2.append(me.QUALITY_INDEX.get(job.get("quality", "high"), me.QUALITIES[2])[1])
            if self.info.get("encodeur"):
                line2.append(f"Encodeur : {self.info['encodeur']}")
        self.details.configure(text=" · ".join(parts) + ("\n" + " · ".join(line2) if line2 else ""))
        if self.minimized is not None:
            try:
                self.minimized.set_text(f"Exportation : {overall * 100:.0f} %")
            except Exception:
                pass

    def draw_bar(self, canvas, fraction, gradient=False):
        t = theme.current()
        canvas.update_idletasks()
        w, h = max(10, canvas.winfo_width()), int(float(canvas.cget("height")))
        canvas.delete("all")
        canvas._track = ui.rounded(w, h, h // 2, t["surface2"], bg=t["surface"])
        canvas.create_image(0, 0, image=canvas._track, anchor="nw")
        fw = int(w * max(0.0, min(1.0, fraction)))
        if fw >= h:
            colors = (t["progress"], t["accent2"]) if gradient else None
            canvas._fill = ui.rounded(fw, h, h // 2, t["progress"], bg=None, gradient=colors)
            canvas.create_image(0, 0, image=canvas._fill, anchor="nw")

    def draw_steps(self):
        t = theme.current()
        for child in self.steps_frame.winfo_children():
            child.destroy()
        job = self.jobs[min(self.current, len(self.jobs) - 1)]
        steps = self.predicted_steps(job)
        current = steps.index(self.step) if self.step in steps else -1
        for i, step in enumerate(steps):
            if i < current or (self.step is None and False):
                icon_name, color = "success", t["success"]
            elif i == current:
                icon_name, color = "dot", t["accent"]
            else:
                icon_name, color = "dot", theme.mix(t["muted"], t["surface"], 0.5)
            line = tk.Frame(self.steps_frame, bg=t["surface"])
            line.pack(fill="x")
            img = ui.icon(icon_name, S(self.root, 14), color)
            lab = tk.Label(line, image=img, bg=t["surface"])
            lab.image = img
            lab.pack(side="left")
            tk.Label(line, text=me.STEPS.get(step, step), font=font("small"), bg=t["surface"],
                     fg=t["text"] if i <= current else t["muted"]).pack(side="left", padx=(S(self.root, 6), 0))

    def rotate_message(self):
        if self.done:
            return
        self.message_index = (self.message_index + 1) % len(MESSAGES)
        try:
            self.message.configure(text=MESSAGES[self.message_index])
            self.modal.after(4000, self.rotate_message)
        except Exception:
            pass

    def toggle_pause(self):
        if self.pause.is_set():
            self.pause.clear()
            self.pause_button.set_text("Pause", "pause")
            self.started_pause = None
        else:
            self.pause.set()
            self.pause_button.set_text("Reprendre", "play")

    def ask_cancel(self):
        choice = ui.message(self.modal, "warning", "Annuler l'exportation ?",
                            "Le fichier en cours sera supprimé. Les fichiers déjà terminés sont conservés.",
                            buttons=[("Continuer l'export", "secondary"), ("Annuler l'export", "danger")])
        if choice == "Annuler l'export":
            self.cancel.set()
            self.pause.clear()
            self.cancel_button.set_enabled(False)
            self.title.configure(text="Annulation en cours…")

    def minimize(self):
        """Cache la fenetre ; une pastille dans GUELAGLOU Video montre le pourcentage et la rouvre."""
        try:
            self.modal.grab_release()
        except Exception:
            pass
        self.modal.withdraw()
        if self.modal.dim:
            self.modal.dim.close()
            self.modal.dim = None
        self.minimized = ui.Button(self.root, "Exportation : 0 %", "download", self.restore, variant="primary", size="sm")
        self.minimized.place(relx=1.0, rely=1.0, x=-S(self.root, 20), y=-S(self.root, 70), anchor="se")

    def restore(self):
        if self.minimized is not None:
            self.minimized.destroy()
            self.minimized = None
        self.modal.dim = ui.Dim(self.root)
        self.modal.deiconify()
        self.modal.lift()
        try:
            self.modal.grab_set()
        except tk.TclError:
            pass

    def finish(self):
        self.done = True
        try:
            import source_lien
            source_lien.forget_copies()               # copie temporaire d'une video en ligne : effacee
        except Exception:
            pass
        if self.minimized is not None:
            self.minimized.destroy()
            self.minimized = None
        self.modal.close("fini")
        try:
            import mes_travaux                         # « Mes travaux » : retrouver plus tard les fichiers exportes
            mes_travaux.add_exports(self.app.video, [r["path"] for r in self.results if r.get("path")])
        except Exception:
            pass
        if self.cancel.is_set() and not self.results:
            ui.toast(self.root, "Exportation annulée. Aucun fichier partiel n'a été laissé.", "info", 4000)
            return
        SuccessModal(self.app, self.results, self.failures, self.jobs, self.open_folder,
                     time.monotonic() - self.started, cancelled=self.cancel.is_set()).show()


# ------------------------------------------------------------------ fenetre de reussite

class SuccessModal:
    def __init__(self, app, results, failures, jobs, open_folder, elapsed, cancelled=False):
        self.app, self.results, self.failures, self.jobs = app, results, failures, jobs
        self.open_folder, self.elapsed, self.cancelled = open_folder, elapsed, cancelled
        self.root = app.root

    def show(self):
        if not self.results:
            details = "\n\n".join(f"{Path(j['destination']).name} : {msg}\n{trace[-800:]}" for j, msg, trace in self.failures)
            choice = ui.message(self.root, "error", "L'exportation n'a pas abouti",
                                "Aucun fichier n'a pu être créé. Les détails techniques expliquent pourquoi.",
                                details=details, buttons=[("Fermer", "secondary"), ("Réessayer", "primary")])
            if choice == "Réessayer":
                ProgressModal(self.app, [j for j, _m, _t in self.failures], self.open_folder).run()
            return
        t = theme.current()
        root = self.root
        prefs = load_json(PREFS, {})
        modal = ui.Modal(root, width=600, radius=24)
        self.modal = modal
        b = modal.body
        kinds = {r["kind"] for r in self.results}
        if len(self.results) > 1:
            title = "Vos créations sont prêtes !"
        else:
            title = SUCCESS_TITLES.get(self.results[0]["kind"], "Votre fichier est prêt !")
        self.check = tk.Canvas(b, width=S(root, 96), height=S(root, 96), bg=t["surface"], highlightthickness=0, bd=0)
        self.check.pack(pady=(S(root, 2), S(root, 6)))
        tk.Label(b, text=title, font=font("hero"), bg=t["surface"], fg=t["text"]).pack()
        main = ("Félicitations ! Votre création a été exportée avec succès. Elle est désormais enregistrée et prête à être "
                "partagée avec le monde.") if "video" in kinds and len(self.results) == 1 else \
            f"Félicitations ! {len(self.results)} fichier{'s' if len(self.results) > 1 else ''} exporté{'s' if len(self.results) > 1 else ''} " \
            f"avec succès, vérifié{'s' if len(self.results) > 1 else ''} et prêt{'s' if len(self.results) > 1 else ''} à être partagé{'s' if len(self.results) > 1 else ''}."
        if self.cancelled:
            main += " L'exportation a été arrêtée avant la fin : seuls les fichiers terminés sont listés."
        tk.Label(b, text=main, font=font("body"), bg=t["surface"], fg=t["muted"], wraplength=S(root, 520),
                 justify="center").pack(pady=(S(root, 4), S(root, 12)))
        first = self.results[0]
        card = tk.Frame(b, bg=t["surface2"], padx=S(root, 14), pady=S(root, 12))
        card.pack(fill="x")
        thumb = tk.Label(card, bg=t["surface2"])
        thumb.grid(row=0, column=0, rowspan=8, sticky="n", padx=(0, S(root, 12)))
        self._thumb = self.thumbnail(first)
        if self._thumb:
            thumb.configure(image=self._thumb)
        import polyglot_video as pv
        rows = [("Nom du fichier", Path(first["path"]).name), ("Emplacement", str(Path(first["path"]).parent)),
                ("Format", me.FORMATS[first["format"]][0]), ("Taille", human_size(first["bytes"]))]
        if first.get("resolution"):
            rows.insert(3, ("Résolution", f"{first['resolution'][0]} × {first['resolution'][1]}"))
        if first.get("quality"):
            rows.append(("Qualité", me.QUALITY_INDEX.get(first["quality"], me.QUALITIES[2])[1]))
        if first.get("duration"):
            rows.append(("Durée", human_time(first["duration"])))
        rows.append(("Temps d'exportation", human_time(self.elapsed)))
        if first.get("language"):
            rows.append(("Langue", pv.LANG_NAMES.get(first["language"], first["language"]).capitalize()))
        if first.get("encoder"):
            rows.append(("Encodeur", first["encoder"]))
        for i, (k, v) in enumerate(rows):
            tk.Label(card, text=k, font=font("small"), bg=t["surface2"], fg=t["muted"], anchor="w").grid(row=i, column=1, sticky="w")
            tk.Label(card, text=v, font=font("small"), bg=t["surface2"], fg=t["text"], anchor="w", wraplength=S(root, 300),
                     justify="left").grid(row=i, column=2, sticky="w", padx=(S(root, 10), 0))
        if len(self.results) > 1 or self.failures:
            lines = [f"✓ {Path(r['path']).name} ({human_size(r['bytes'])})" for r in self.results[1:6]]
            if len(self.results) > 6:
                lines.append(f"… et {len(self.results) - 6} autres")
            lines += [f"✗ {Path(j['destination']).name} : {msg}" for j, msg, _t in self.failures]
            tk.Label(b, text="\n".join(lines), font=font("small"), bg=t["surface"],
                     fg=t["danger"] if self.failures else t["text"], justify="left", anchor="w",
                     wraplength=S(root, 540)).pack(fill="x", pady=(S(root, 8), 0))
        notes = [n for r in self.results for n in r.get("notes", [])]
        if notes:
            tk.Label(b, text="ℹ " + " ".join(dict.fromkeys(notes))[:300], font=font("tiny"), bg=t["surface"], fg=t["muted"],
                     justify="left", anchor="w", wraplength=S(root, 540)).pack(fill="x", pady=(S(root, 4), 0))
        row = tk.Frame(b, bg=t["surface"])
        row.pack(fill="x", pady=(S(root, 16), 0))
        playable = first["kind"] in ("video", "audio")
        ui.Button(row, "Lire la vidéo" if first["kind"] == "video" else ("Écouter" if playable else "Ouvrir le fichier"),
                  "play-circle", lambda: self.open_file(first["path"]), variant="primary", size="lg", bg="surface").pack(
            fill="x", padx=S(root, 3))
        row2 = tk.Frame(b, bg=t["surface"])
        row2.pack(fill="x", pady=(S(root, 8), 0))
        for label, icon_name, command in (("Ouvrir le dossier", "folder", lambda: self.show_in_folder(first["path"])),
                                          ("Copier le chemin", "copy", lambda: self.copy_path(first["path"])),
                                          ("Nouvelle exportation", "download", self.new_export),
                                          ("Terminer", "check", lambda: modal.close("fin"))):
            index = len(row2.winfo_children())
            ui.Button(row2, label, icon_name, command, bg="surface", size="sm").grid(
                row=index // 2, column=index % 2, sticky="ew", padx=S(root, 3), pady=S(root, 3))
        row2.columnconfigure(0, weight=1, uniform="b")
        row2.columnconfigure(1, weight=1, uniform="b")
        if self.failures:
            ui.Button(b, "Relancer les exportations échouées", "reset", self.retry, variant="outline", bg="surface",
                      size="sm").pack(fill="x", pady=(S(root, 8), 0))
        tk.Label(b, text="Merci de créer avec GUELAGLOU Vidéo.", font=font("tiny"), bg=t["surface"], fg=t["muted"]).pack(pady=(S(root, 12), 0))
        modal.after(60, self.animate_check)
        if prefs.get("confettis", True):
            modal.after(200, self.confetti)
        if self.open_folder:
            modal.after(900, lambda: self.show_in_folder(first["path"], quiet=True))
        modal.show()

    def thumbnail(self, result):
        try:
            from PIL import Image, ImageTk
            if result["kind"] == "video" and result["format"] != "gif":
                import av
                with av.open(result["path"]) as c:
                    for i, frame in enumerate(c.decode(video=0)):
                        if i >= 12:
                            break
                    pil = frame.to_image()
            elif result["kind"] == "video":
                pil = Image.open(result["path"]).convert("RGB")
            else:
                pil = Image.new("RGB", (160, 100), theme.current()["accent"])
                icon_pil = ui.icon_pil({"audio": "music", "subtitles": "captions"}.get(result["kind"], "file-text"), 48, "#FFFFFF")
                pil.paste(icon_pil, (56, 26), icon_pil)
            pil.thumbnail((S(self.root, 150), S(self.root, 150)))
            return ImageTk.PhotoImage(pil)
        except Exception:
            return None

    def animate_check(self):
        """Cercle qui se dessine, puis la coche (environ 650 ms)."""
        t = theme.current()
        c = self.check
        size = S(self.root, 96)
        pad = S(self.root, 8)
        state = {"f": 0}

        def step():
            f = state["f"] = state["f"] + 1
            c.delete("all")
            circle = min(1.0, f / 14)
            c.create_oval(pad, pad, size - pad, size - pad, fill=theme.mix(t["success"], t["surface"], 0.85), outline="")
            c.create_arc(pad, pad, size - pad, size - pad, start=90, extent=-359.9 * circle, style="arc",
                         outline=t["success"], width=S(self.root, 5))
            if f > 10:
                k = min(1.0, (f - 10) / 10)
                pts = [(0.30, 0.52), (0.44, 0.66), (0.71, 0.38)]
                pts = [(pad + (size - 2 * pad) * x, pad + (size - 2 * pad) * y) for x, y in pts]
                first_len = min(1.0, k * 2)
                x1 = pts[0][0] + (pts[1][0] - pts[0][0]) * first_len
                y1 = pts[0][1] + (pts[1][1] - pts[0][1]) * first_len
                c.create_line(pts[0][0], pts[0][1], x1, y1, fill=t["success"], width=S(self.root, 6), capstyle="round")
                if k > 0.5:
                    k2 = (k - 0.5) * 2
                    x2 = pts[1][0] + (pts[2][0] - pts[1][0]) * k2
                    y2 = pts[1][1] + (pts[2][1] - pts[1][1]) * k2
                    c.create_line(pts[1][0], pts[1][1], x2, y2, fill=t["success"], width=S(self.root, 6), capstyle="round")
            if f < 22:
                c.after(28, step)
        step()

    def confetti(self):
        """Confettis discrets sur le fond voile (2,5 s)."""
        dim = self.modal.dim
        if not dim or not dim.canvas:
            return
        t = theme.current()
        c = dim.canvas
        w, h = c.winfo_width(), c.winfo_height()
        colors = [t["accent"], t["accent2"], t["highlight"], "#FBBF24", "#F472B6", "#34D399", "#60A5FA"]
        pieces = []
        for _ in range(90):
            x = random.uniform(0, w)
            y = random.uniform(-h * 0.6, -10)
            size = random.uniform(5, 11) * (S(self.root, 10) / 10)
            item = c.create_rectangle(x, y, x + size, y + size * 0.45, fill=random.choice(colors), outline="")
            pieces.append([item, random.uniform(-1.5, 1.5), random.uniform(4, 9)])
        state = {"f": 0}

        def step():
            state["f"] += 1
            try:
                for piece in pieces:
                    c.move(piece[0], piece[1] + 1.2 * __import__("math").sin(state["f"] / 6 + piece[2]), piece[2])
                if state["f"] < 90:
                    c.after(28, step)
                else:
                    for piece in pieces:
                        c.delete(piece[0])
            except tk.TclError:
                pass
        step()

    def open_file(self, path):
        try:
            os.startfile(path)
        except Exception as error:
            ui.message(self.modal, "error", "Impossible d'ouvrir le fichier", "Aucun programme n'est associé à ce type de fichier.",
                       details=str(error))

    def show_in_folder(self, path, quiet=False):
        try:
            subprocess.Popen(["explorer", "/select,", str(Path(path))])
        except Exception as error:
            if not quiet:
                ui.message(self.modal, "error", "Dossier introuvable", str(error))

    def copy_path(self, path):
        self.root.clipboard_clear()
        self.root.clipboard_append(str(path))
        ui.toast(self.modal, "Chemin copié dans le presse-papiers.")

    def new_export(self):
        self.modal.close("nouvelle")
        self.root.after(100, lambda: open_center(self.app))

    def retry(self):
        jobs = [j for j, _m, _t in self.failures]
        self.modal.close("relancer")
        self.root.after(100, lambda: ProgressModal(self.app, jobs, self.open_folder).run())


def open_center(app):
    """Point d'entree (bouton « Exporter ma vidéo » de GUELAGLOU Video)."""
    if app.audio and app.audio.playing:
        app.toggle()
    return ExportCenter(app)
