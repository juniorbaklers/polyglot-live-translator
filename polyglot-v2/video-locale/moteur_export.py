# GUIDE -- moteur d'exportation de GUELAGLOU Video (sans interface ; utilise par centre_export.py).
#  - CONTENTS      : ce que l'on peut exporter (video traduite + sous-titres, doublage, audio seul, fichiers...).
#  - FORMATS       : conteneurs video (MP4, MOV, MKV, AVI, WebM, GIF), audio, sous-titres, transcription.
#  - QUALITIES     : niveaux de qualite (Economique ... Sans perte) -> reglages de chaque encodeur.
#  - Capabilities  : detecte ce que l'ordinateur sait vraiment encoder (NVIDIA, AMD, Intel, processeur),
#                    avec les limites de taille (ex. H.264 NVIDIA limite a 4096 px) ; garde le resultat 30 jours.
#  - run_job()     : execute UNE sortie (avec progression reelle, pause, annulation, verification du fichier).
#  - estimate()    : taille et duree estimees d'une sortie.
# Le fichier d'origine n'est jamais modifie ; on ecrit dans un fichier temporaire, renomme a la fin.
# Licences : PyAV (BSD-3) / FFmpeg (LGPL) ; SVT-AV1 (BSD-2 + brevets AOM) ; libvpx (BSD-3) ; LAME (LGPL) ;
#            Opus (BSD-3) ; FLAC (BSD-3) ; libx264 / libx265 (GPL, autorises par l'utilisateur le 15/12/2026).
"""Moteur d'exportation de GUELAGLOU Video : video, audio, sous-titres et transcription."""
import csv
import io
import json
import os
import threading
import time
import zipfile
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

import export_video as ev
import rendu_format as rf

ROOT = Path(__file__).resolve().parent.parent
CAPS_FILE = ROOT / "glou_encodeurs.json"

# ------------------------------------------------------------------ ce que l'on exporte
# cle -> (libelle, type, reglages) ; type : video, audio, subtitles, transcript, bundle
CONTENTS = {
    "video_traduite_st": ("Vidéo traduite avec sous-titres", "video", {"subs": "burn", "subs_lang": "translation", "audio": "original"}),
    "video_originale_st": ("Vidéo originale avec sous-titres", "video", {"subs": "burn", "subs_lang": "original", "audio": "original"}),
    "video_doublage": ("Vidéo traduite avec doublage", "video", {"subs": "none", "audio": "dub_replace"}),
    "video_doublage_st": ("Vidéo traduite avec doublage et sous-titres", "video", {"subs": "burn", "subs_lang": "translation", "audio": "dub_replace"}),
    "video_bilingue": ("Vidéo avec sous-titres bilingues", "video", {"subs": "burn", "subs_lang": "bilingual", "audio": "original"}),
    "video_incrustes": ("Vidéo avec sous-titres incrustés", "video", {"subs": "burn", "subs_lang": "translation", "audio": "original"}),
    "video_piste_st": ("Vidéo avec piste de sous-titres désactivable", "video", {"subs": "soft", "subs_lang": "translation", "audio": "original"}),
    "video_sans_st": ("Vidéo sans sous-titres", "video", {"subs": "none", "audio": "original"}),
    "video_sans_audio": ("Vidéo sans audio", "video", {"subs": "burn", "subs_lang": "translation", "audio": "none"}),
    "video_original_doublage": ("Vidéo avec son original et doublage", "video", {"subs": "burn", "subs_lang": "translation", "audio": "dub_mix"}),
    "video_reduit_doublage": ("Vidéo avec son original réduit et doublage", "video", {"subs": "burn", "subs_lang": "translation", "audio": "dub_bg"}),
    # Phase 2 (18/12/2026) : la voix d'origine est retiree (Demucs), la musique et les bruits restent.
    "video_doublage_musique": ("Vidéo traduite avec doublage, musique gardée", "video", {"subs": "burn", "subs_lang": "translation", "audio": "dub_music"}),
    "audio_original": ("Audio original uniquement", "audio", {"audio": "original"}),
    "audio_traduit": ("Audio traduit uniquement (voix de doublage)", "audio", {"audio": "dub_only"}),
    "audio_traduit_musique": ("Audio traduit avec la musique d'origine", "audio", {"audio": "dub_music"}),
    "st_originaux": ("Sous-titres originaux uniquement", "subtitles", {"subs_lang": "original"}),
    "st_traduits": ("Sous-titres traduits uniquement", "subtitles", {"subs_lang": "translation"}),
    "transcription_originale": ("Transcription originale", "transcript", {"subs_lang": "original"}),
    "transcription_traduite": ("Transcription traduite", "transcript", {"subs_lang": "translation"}),
    "transcription_bilingue": ("Transcription bilingue", "transcript", {"subs_lang": "bilingual"}),
    "complete": ("Exportation complète (vidéo + sous-titres + transcription)", "bundle", {}),
}

# format -> (libelle, type, extension, description)
FORMATS = {
    "mp4": ("MP4", "video", ".mp4", "Le plus compatible : téléphones, réseaux sociaux, ordinateurs."),
    "mov": ("MOV", "video", ".mov", "Format Apple (iPhone, Mac, Final Cut)."),
    "mkv": ("MKV", "video", ".mkv", "Très souple : plusieurs pistes audio et sous-titres."),
    "avi": ("AVI", "video", ".avi", "Ancien format, pour les vieux lecteurs."),
    "webm": ("WebM", "video", ".webm", "Pour le web (VP9 ou AV1)."),
    "gif": ("GIF animé", "video", ".gif", "Image animée sans son (courte, légère)."),
    "mp3": ("MP3", "audio", ".mp3", "Audio universel."),
    "wav": ("WAV", "audio", ".wav", "Audio sans compression."),
    "aac": ("AAC", "audio", ".aac", "Audio compact de bonne qualité."),
    "flac": ("FLAC", "audio", ".flac", "Audio sans perte, compressé."),
    "m4a": ("M4A", "audio", ".m4a", "AAC pour Apple et la plupart des lecteurs."),
    "ogg": ("OGG (Opus)", "audio", ".ogg", "Audio libre, très efficace."),
    "srt": ("SRT", "subtitles", ".srt", "Sous-titres universels (YouTube, VLC...)."),
    "ass": ("ASS", "subtitles", ".ass", "Sous-titres avec le style choisi."),
    "vtt": ("VTT", "subtitles", ".vtt", "Sous-titres pour le web (WebVTT)."),
    "ssa": ("SSA", "subtitles", ".ssa", "Ancien format de sous-titres stylés."),
    "txt": ("TXT", "transcript", ".txt", "Texte simple."),
    "docx": ("DOCX", "transcript", ".docx", "Document Word."),
    "pdf": ("PDF", "transcript", ".pdf", "Document à imprimer ou partager."),
    "xlsx": ("XLSX", "transcript", ".xlsx", "Tableau Excel (début, fin, textes)."),
    "json": ("JSON", "transcript", ".json", "Données pour d'autres logiciels."),
    "csv": ("CSV", "transcript", ".csv", "Tableau simple (Excel, LibreOffice...)."),
}
VIDEO_CODECS = {"h264": "H.264", "hevc": "H.265 / HEVC", "av1": "AV1", "vp9": "VP9", "ffv1": "FFV1 (sans perte)",
                "mpeg4": "MPEG-4 (secours)", "gif": "GIF"}
CONTAINER_CODECS = {"mp4": ["h264", "hevc", "av1"], "mov": ["h264", "hevc"], "mkv": ["h264", "hevc", "av1", "vp9", "ffv1"],
                    "avi": ["mpeg4", "h264"], "webm": ["vp9", "av1"], "gif": ["gif"]}
CONTAINER_AUDIO = {"mp4": "aac", "mov": "aac", "mkv": "aac", "avi": "mp3", "webm": "opus", "gif": None}
MUXERS = {"mp4": "mp4", "mov": "mov", "mkv": "matroska", "avi": "avi", "webm": "webm"}
SOFT_SUBS = {"mkv": "subrip", "mp4": "mov_text", "mov": "mov_text", "webm": "webvtt"}

ENGINES = {"auto": "Automatique", "nvenc": "NVIDIA NVENC", "amf": "AMD AMF", "qsv": "Intel Quick Sync", "cpu": "Processeur (CPU)",
           "mf": "Encodeur de Windows"}
ENCODER_NAMES = {
    "h264": {"nvenc": "h264_nvenc", "amf": "h264_amf", "qsv": "h264_qsv", "cpu": "libx264", "mf": "h264_mf"},
    "hevc": {"nvenc": "hevc_nvenc", "amf": "hevc_amf", "qsv": "hevc_qsv", "cpu": "libx265", "mf": "hevc_mf"},
    "av1": {"nvenc": "av1_nvenc", "amf": "av1_amf", "qsv": "av1_qsv", "cpu": "libsvtav1"},
    "vp9": {"qsv": "vp9_qsv", "cpu": "libvpx-vp9"},
    "ffv1": {"cpu": "ffv1"}, "mpeg4": {"cpu": "mpeg4"}, "gif": {"cpu": "gif"},
}
PIX = {"h264_nvenc": "yuv420p", "hevc_nvenc": "yuv420p", "av1_nvenc": "yuv420p", "h264_amf": "nv12", "hevc_amf": "nv12",
       "av1_amf": "nv12", "h264_qsv": "nv12", "hevc_qsv": "nv12", "av1_qsv": "nv12", "vp9_qsv": "nv12",
       "h264_mf": "nv12", "hevc_mf": "nv12", "libx264": "yuv420p", "libx265": "yuv420p", "libsvtav1": "yuv420p", "libvpx-vp9": "yuv420p", "ffv1": "bgr0",
       "mpeg4": "yuv420p", "gif": "rgb8"}

# niveau -> (libelle, description, bits par pixel et par image, qualite constante pour 0..51)
QUALITIES = [
    ("eco", "Économique", "Fichier léger, partage rapide.", 0.045, 32),
    ("standard", "Standard", "Bonne qualité, compression équilibrée.", 0.075, 26),
    ("high", "Haute qualité", "Excellent compromis qualité / poids.", 0.11, 22),
    ("very_high", "Très haute qualité", "Conservation maximale des détails.", 0.16, 19),
    ("pro", "Professionnelle", "Débit élevé pour les productions exigeantes.", 0.26, 16),
    ("lossless", "Sans perte", "Aucune perte (FFV1 dans MKV ; fichiers très lourds).", 1.2, 0),
    ("custom", "Personnalisée", "Débit, compression et fréquence d'images à votre main.", 0.11, 22),
]
QUALITY_INDEX = {q[0]: q for q in QUALITIES}
AUDIO_CODECS = {"aac": ("aac", "fltp"), "mp3": ("libmp3lame", "fltp"), "opus": ("libopus", "flt"),
                "flac": ("flac", "s16"), "pcm": ("pcm_s16le", "s16"), "vorbis": ("vorbis", "fltp")}
AUDIO_FORMAT_CODEC = {"mp3": ("mp3", "mp3"), "wav": ("pcm", "wav"), "aac": ("aac", "adts"), "flac": ("flac", "flac"),
                      "m4a": ("aac", "ipod"), "ogg": ("opus", "ogg")}

STEPS = {"prepare": "Préparation de votre projet", "analyse": "Analyse de la vidéo", "format": "Adaptation du format",
         "subs": "Synchronisation des sous-titres", "dub": "Génération du doublage", "translate": "Traduction des textes",
         "optimise": "Optimisation de la qualité", "encode": "Encodage de la vidéo", "audio": "Encodage de l'audio",
         "write": "Écriture du fichier", "finalise": "Finalisation du fichier"}


class Cancelled(Exception):
    pass


# ------------------------------------------------------------------ capacites de l'ordinateur

def _try_encoder(name, w, h, options=None, pix=None):
    """Essaie vraiment l'encodeur (3 images en memoire). Renvoie None si OK, sinon le message d'erreur."""
    import av
    import numpy as np
    try:
        buffer = io.BytesIO()
        with av.open(buffer, "w", format="matroska") as out:
            stream = out.add_stream(name, rate=25, options=dict(options or {}))
            stream.width, stream.height, stream.pix_fmt = w, h, pix or PIX.get(name, "yuv420p")
            for i in range(3):
                frame = av.VideoFrame.from_ndarray(np.full((h, w, 3), 30 * i, np.uint8), format="rgb24")
                for packet in stream.encode(frame.reformat(format=stream.pix_fmt)):
                    out.mux(packet)
            for packet in stream.encode():
                out.mux(packet)
        return None
    except Exception as error:
        return str(error) or error.__class__.__name__


class Capabilities:
    """Ce que cet ordinateur sait encoder : {(codec, moteur): {"ok": bool, "max": [w, h] ou None, "erreur": str}}."""

    SIZES = [(1920, 1080), (3840, 2160), (7680, 4320)]

    def __init__(self):
        self.data = {}
        self.ready = False
        self.lock = threading.Lock()

    def load(self):
        try:
            saved = json.loads(CAPS_FILE.read_text(encoding="utf-8"))
            if time.time() - saved.get("date", 0) < 30 * 86400 and saved.get("version") == 2:
                self.data = {tuple(k.split("|")): v for k, v in saved["caps"].items()}
                self.ready = True
                return True
        except (OSError, ValueError, KeyError):
            pass
        return False

    def detect(self, progress=None):
        """Teste chaque codec / moteur (quelques secondes) ; plus grande taille acceptee jusqu'a la 8K."""
        result = {}
        pairs = [(codec, engine) for codec, engines in ENCODER_NAMES.items() for engine in engines]
        for index, (codec, engine) in enumerate(pairs):
            name = ENCODER_NAMES[codec][engine]
            error = _try_encoder(name, 640, 360)
            entry = {"ok": error is None, "max": None, "erreur": error, "nom": name}
            if error is None and codec not in ("gif",):
                for w, h in self.SIZES:
                    if _try_encoder(name, w, h) is None:
                        entry["max"] = [w, h]
                    else:
                        break
            result[(codec, engine)] = entry
            if progress:
                progress((index + 1) / len(pairs))
        with self.lock:
            self.data, self.ready = result, True
        try:
            CAPS_FILE.write_text(json.dumps({"version": 2, "date": time.time(),
                                             "caps": {"|".join(k): v for k, v in result.items()}}, indent=1), encoding="utf-8")
        except OSError:
            pass
        return result

    def engines_for(self, codec):
        return [engine for engine in ENCODER_NAMES.get(codec, {}) if self.data.get((codec, engine), {}).get("ok")]

    def check(self, codec, engine, w, h):
        """(possible, explication). engine 'auto' = le premier qui convient (GPU d'abord)."""
        if not self.ready:
            return True, "Détection des capacités en cours…"
        engines = [engine] if engine != "auto" else ["nvenc", "amf", "qsv", "cpu", "mf"]
        reasons = []
        for e in engines:
            entry = self.data.get((codec, e))
            if entry is None:
                reasons.append(f"{ENGINES.get(e, e)} ne propose pas {VIDEO_CODECS.get(codec, codec)}")
                continue
            if not entry["ok"]:
                reasons.append(f"{ENGINES.get(e, e)} : non disponible sur cet ordinateur")
                continue
            limit = entry.get("max")
            if codec != "gif" and limit and (max(w, h) > max(limit) or min(w, h) > min(limit)):
                reasons.append(f"{ENGINES.get(e, e)} : limité à {limit[0]} × {limit[1]}")
                continue
            return True, f"{ENGINES.get(e, e)} ({entry['nom']})"
        return False, " ; ".join(reasons) or "Non disponible"

    def best(self, codec, engine, w, h):
        """Liste ordonnee des encodeurs a essayer : (nom, moteur)."""
        order = ([engine] if engine not in ("auto", None) else []) + ["nvenc", "amf", "qsv", "cpu", "mf"]
        seen, result = set(), []
        for e in order:
            if e in seen or e not in ENCODER_NAMES.get(codec, {}):
                continue
            seen.add(e)
            entry = self.data.get((codec, e)) if self.ready else None
            if entry is not None and not entry["ok"]:
                continue
            limit = entry.get("max") if entry else None
            if codec != "gif" and limit and (max(w, h) > max(limit) or min(w, h) > min(limit)):
                continue
            result.append((ENCODER_NAMES[codec][e], e))
        return result


CAPS = Capabilities()


def encoder_options(name, quality, w, h, fps, bitrate=None, crf=None):
    """Reglages de l'encodeur pour un niveau de qualite. Renvoie (options, debit en bit/s ou None)."""
    q = QUALITY_INDEX.get(quality, QUALITY_INDEX["high"])
    cq = crf if crf is not None else q[4]
    target = bitrate or int(w * h * fps * q[3])
    lossless = quality == "lossless"
    if name.endswith("_nvenc"):
        if lossless:
            return {"preset": "p7", "tune": "lossless"}, None
        if bitrate:
            return {"preset": "p5", "rc": "vbr"}, target
        return {"preset": "p5", "rc": "vbr", "cq": str(cq)}, int(target * 1.6)
    if name.endswith("_amf"):
        if bitrate:
            return {"quality": "quality", "rc": "vbr_peak"}, target
        return {"quality": "quality", "rc": "cqp", "qp_i": str(cq), "qp_p": str(cq + 2), "qp_b": str(cq + 4)}, None
    if name.endswith("_qsv"):
        return ({"preset": "slower"} if bitrate else {"global_quality": str(cq), "preset": "slower"}), target if bitrate else None
    if name.endswith("_mf"):
        return {"hw_encoding": "1", "rate_control": "quality" if not bitrate else "cbr",
                "quality": str(max(1, min(100, 100 - cq * 2)))}, target
    if name in ("libx264", "libx265"):
        if lossless:
            return ({"preset": "medium", "qp": "0"} if name == "libx264" else {"preset": "medium", "x265-params": "lossless=1"}), None
        if bitrate:
            return {"preset": "medium"}, target
        return {"preset": "medium", "crf": str(cq if name == "libx264" else cq + 2)}, None
    if name == "libsvtav1":
        return ({"preset": "8"} if bitrate else {"preset": "8", "crf": str(min(63, cq + 8))}), target if bitrate else None
    if name == "libvpx-vp9":
        if bitrate:
            return {"deadline": "good", "cpu-used": "4", "row-mt": "1"}, target
        return {"deadline": "good", "cpu-used": "4", "row-mt": "1", "crf": str(min(63, cq + 8)), "b": "0"}, None
    if name == "ffv1":
        return {"level": "3", "slices": "16", "slicecrc": "1"}, None
    if name == "mpeg4":
        return {"qscale": str(max(1, min(31, cq // 7)))}, None
    return {}, None


def estimate(duration, w, h, fps, quality, bitrate=None, audio_bitrate=192_000, codec="h264", kind="video", engine="auto"):
    """Taille (octets) et temps d'encodage (secondes) estimes."""
    q = QUALITY_INDEX.get(quality, QUALITY_INDEX["high"])
    if kind == "audio":
        size = duration * audio_bitrate / 8
        return int(size), max(1.0, duration / 40)
    if kind in ("subtitles", "transcript"):
        return 20_000, 1.0
    efficiency = {"h264": 1.0, "hevc": 0.62, "av1": 0.55, "vp9": 0.68, "ffv1": 1.0, "mpeg4": 1.6, "gif": 2.5}.get(codec, 1.0)
    video_bps = bitrate or w * h * fps * q[3] * efficiency
    if quality == "lossless":
        video_bps = w * h * fps * 24 * 0.45
    size = duration * (video_bps + (audio_bitrate if codec != "gif" else 0)) / 8
    pixels = w * h * fps
    speed = {"nvenc": 2.6e8, "amf": 1.4e8, "qsv": 1.6e8, "cpu": 4.0e7, "mf": 8.0e7}.get(engine if engine != "auto" else "nvenc", 1.0e8)
    if codec in ("av1",) and engine in ("cpu", "auto"):
        speed = 1.6e7
    if codec == "vp9":
        speed = 8e6
    if codec == "gif":
        speed = 2.5e7
    # le cadrage et les sous-titres (Python) limitent le debit a ~5e7 pixels/s, mesure sur l'ordinateur (RTX 3070)
    speed = min(speed, 5.0e7)
    return int(size), max(2.0, duration * pixels / speed + 2.0)


# ------------------------------------------------------------------ outils

def _source_items(items, lang):
    """Phrases a utiliser : traduction, original ou bilingue."""
    result = []
    for item in items:
        copy = dict(item)
        if lang == "original":
            copy["translation"] = item.get("original") or item.get("translation", "")
        result.append(copy)
    return result


def _clip_items(items, start, end):
    """Phrases d'un extrait, decalees pour commencer a 0."""
    if start is None and end is None:
        return items
    start = start or 0.0
    result = []
    for item in items:
        if end is not None and item["start"] >= end:
            continue
        if item["end"] <= start:
            continue
        copy = dict(item)
        copy["start"] = max(0.0, item["start"] - start)
        copy["end"] = max(copy["start"] + 0.2, min(item["end"], end if end is not None else item["end"]) - start)
        result.append(copy)
    return result


def _wait(pause, cancel):
    while pause is not None and pause.is_set():
        if cancel.is_set():
            raise Cancelled()
        time.sleep(0.1)
    if cancel.is_set():
        raise Cancelled()


def translate_items(items, language, target, progress=None, cancel=None):
    """Traduit les phrases (texte d'origine) vers une autre langue avec le moteur local (ou l'IA en ligne active)."""
    import polyglot_video as pv
    _model, _name, engine = pv.load_tools(None, None, need_whisper=False)
    engine.require_languages(language, target)
    result = []
    for index, item in enumerate(items):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        text = item.get("original") or ""
        if hasattr(engine, "translate_passage"):
            translation = engine.translate_passage(text, language, target)
        else:
            translation = engine.translate_text(text, language, target, final=True)
        copy = dict(item)
        copy["translation"] = translation or text
        result.append(copy)
        if progress:
            progress((index + 1) / max(1, len(items)))
    return result


# ------------------------------------------------------------------ fichiers texte

def write_subtitles(path, items, fmt, style=None, size=(1920, 1080), target=None, language=None, bilingual=False):
    path = Path(path)
    if fmt == "srt":
        return ev.write_srt(path, items, bilingual=bilingual)
    if fmt == "ass":
        st = dict(style or {})
        if bilingual:
            st["layout"] = "bilingue"
        return ev.write_ass(path, items, st, size[0], size[1], target, language)
    if fmt == "vtt":
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("WEBVTT\n\n")
            for number, item in enumerate(items, 1):
                text = item["translation"]
                if bilingual and item.get("original") and item["original"] != text:
                    text = f"{item['original']}\n{text}"
                a, b = ev.srt_time(item["start"]).replace(",", "."), ev.srt_time(item["end"]).replace(",", ".")
                handle.write(f"{number}\n{a} --> {b}\n{text}\n\n")
        return path
    if fmt == "ssa":
        s = ev.full_style(style)
        font_name = "Arial"
        size_px = max(12, int(s["size"] / 100 * size[1]))
        lines = ["[Script Info]", "; Cree par GUELAGLOU Video", "ScriptType: v4.00", f"PlayResX: {size[0]}", f"PlayResY: {size[1]}", "",
                 "[V4 Styles]",
                 "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, TertiaryColour, BackColour, Bold, Italic, "
                 "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, AlphaLevel, Encoding",
                 f"Style: GUELAGLOU,{font_name},{size_px},{_ssa_color(s['color'])},{_ssa_color(s['highlight'])},"
                 f"{_ssa_color(s['outline_color'])},{_ssa_color(s['shadow_color'])},-1,0,1,2,1,2,30,30,{int(size[1] * 0.06)},0,1",
                 "", "[Events]", "Format: Marked, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
        for item in items:
            text = item["translation"]
            if bilingual and item.get("original") and item["original"] != text:
                text = item["original"] + r"\N" + text
            lines.append(f"Dialogue: Marked=0,{ev.ass_time(item['start'])},{ev.ass_time(item['end'])},GUELAGLOU,,0000,0000,0000,,{text}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
        return path
    raise ValueError(f"Format de sous-titres inconnu : {fmt}")


def _ssa_color(value):
    r, g, b = ev.hex_rgb(value)
    return str(b * 65536 + g * 256 + r)


def _rows(items, lang):
    rows = []
    for item in items:
        rows.append({"debut": ev.srt_time(item["start"]), "fin": ev.srt_time(item["end"]),
                     "original": item.get("original", ""), "traduction": item.get("translation", "")})
    return rows


def write_transcript(path, items, fmt, lang="translation", title="Transcription", language=None, target=None):
    path = Path(path)
    rows = _rows(items, lang)
    names = {"translation": "traduction", "original": "original", "bilingual": "bilingue"}

    def text_of(row):
        if lang == "original":
            return row["original"] or row["traduction"]
        if lang == "bilingual" and row["original"] and row["original"] != row["traduction"]:
            return f"{row['traduction']}\n{row['original']}"
        return row["traduction"]
    if fmt == "txt":
        with open(path, "w", encoding="utf-8-sig") as handle:
            handle.write(f"{title}\n\n")
            for row in rows:
                handle.write(f"[{row['debut'][:8]}] {text_of(row)}\n")
        return path
    if fmt == "json":
        path.write_text(json.dumps({"titre": title, "langue_source": language, "langue_cible": target, "contenu": names.get(lang),
                                    "phrases": [{"debut": i["start"], "fin": i["end"], "original": i.get("original", ""),
                                                 "traduction": i.get("translation", "")} for i in items]},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    if fmt == "csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=";")
            columns = ["Début", "Fin"] + (["Original", "Traduction"] if lang == "bilingual" else
                                          ["Original"] if lang == "original" else ["Traduction"])
            writer.writerow(columns)
            for row in rows:
                values = [row["debut"], row["fin"]]
                values += [row["original"], row["traduction"]] if lang == "bilingual" else \
                          [row["original"]] if lang == "original" else [row["traduction"]]
                writer.writerow(values)
        return path
    if fmt == "docx":
        import docx
        from docx.shared import Pt, RGBColor
        document = docx.Document()
        document.add_heading(title, level=1)
        for row in rows:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(f"[{row['debut'][:8]}]  ")
            run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
            run.font.size = Pt(9)
            main = row["original"] if lang == "original" else row["traduction"]
            paragraph.add_run(main)
            if lang == "bilingual" and row["original"] and row["original"] != row["traduction"]:
                extra = document.add_paragraph().add_run(row["original"])
                extra.italic = True
                extra.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
        document.save(str(path))
        return path
    if fmt == "xlsx":
        return _write_xlsx(path, rows, lang, title)
    if fmt == "pdf":
        return _write_pdf(path, rows, lang, title, target)
    raise ValueError(f"Format de transcription inconnu : {fmt}")


def _write_xlsx(path, rows, lang, title):
    """Classeur Excel minimal (format Office Open XML, ecrit avec zipfile : aucune bibliotheque en plus)."""
    columns = ["Début", "Fin"] + (["Original", "Traduction"] if lang == "bilingual" else
                                  ["Original"] if lang == "original" else ["Traduction"])
    data = [columns]
    for row in rows:
        values = [row["debut"], row["fin"]]
        values += [row["original"], row["traduction"]] if lang == "bilingual" else \
                  [row["original"]] if lang == "original" else [row["traduction"]]
        data.append(values)

    def col(i):
        return chr(ord("A") + i)
    sheet_rows = []
    for r, values in enumerate(data, 1):
        bold = ' s="1"' if r == 1 else ""
        cells = "".join(f'<c r="{col(c)}{r}" t="inlineStr"{bold}><is><t xml:space="preserve">'
                        f'{escape(str(v))}</t></is></c>' for c, v in enumerate(values))
        sheet_rows.append(f'<row r="{r}">{cells}</row>')
    widths = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
                     for i, w in enumerate([14, 14] + [70] * (len(columns) - 2)))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
             f'</sheetView></sheetViews><cols>{widths}</cols><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(title[:31])}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
        '<cellXfs count="2"><xf fontId="0"/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


COMPLEX_SCRIPTS = {"zh", "ja", "ko", "ar", "fa", "hi", "am"}     # ecritures qui demandent une mise en forme (HarfBuzz)
# Polices de Windows qui contiennent ces ecritures (la premiere trouvee est utilisee).
SCRIPT_PDF_FONTS = {"zh": ["Deng.ttf", "msyh.ttc", "simsun.ttc"], "ja": ["YuGothR.ttc", "meiryo.ttc", "msgothic.ttc"],
                    "ko": ["malgun.ttf"], "ar": ["segoeui.ttf", "arial.ttf"], "fa": ["segoeui.ttf", "arial.ttf"],
                    "hi": ["Nirmala.ttc", "Nirmala.ttf", "mangal.ttf"], "am": ["ebrima.ttf", "nyala.ttf"]}


def _write_pdf(path, rows, lang, title, target):
    """PDF a texte selectionnable (fpdf2, LGPL-3.0). Chinois, japonais, coreen, arabe, persan, hindi,
    amharique : mise en forme par HarfBuzz (uharfbuzz, Apache-2.0 / MIT) et police Windows adaptee.
    Si quelque chose manque (police, composant), pages image dessinees avec Pillow en secours."""
    try:
        return _write_pdf_text(path, rows, lang, title, target)
    except Exception as error:
        print("PDF texte impossible, pages image :", error, flush=True)
        return _write_pdf_image(path, rows, lang, title, target)


def _add_font_file(pdf, family, filename):
    """Ajoute une police (.ttf ou .ttc) aux styles normal et gras ; False si impossible."""
    path = ev.FONTS_DIR / filename
    if not path.is_file():
        return False
    for style in ("", "B"):
        try:
            pdf.add_font(family, style, str(path))
        except Exception:
            try:
                pdf.add_font(family, style, str(path), collection_font_number=0)
            except Exception:
                return False
    return True


def _write_pdf_text(path, rows, lang, title, target):
    from fpdf import FPDF
    regular = ev.find_font("segoeui.ttf") or ev.find_font("arial.ttf")
    bold = ev.find_font("segoeuib.ttf") or regular
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("GUELAGLOU", "", regular)
    pdf.add_font("GUELAGLOU", "B", bold)
    if target in COMPLEX_SCRIPTS:
        if not any(_add_font_file(pdf, "ECRITURE", name) for name in SCRIPT_PDF_FONTS[target]):
            raise RuntimeError("aucune police Windows pour cette écriture")
        pdf.set_fallback_fonts(["ECRITURE"])
        pdf.set_text_shaping(True)               # demande uharfbuzz ; sinon exception -> pages image
    pdf.add_page()
    pdf.set_font("GUELAGLOU", "B", 18)
    pdf.multi_cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    for row in rows:
        main = row["original"] if lang == "original" else row["traduction"]
        pdf.set_font("GUELAGLOU", "", 8.5)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(0, 5, row["debut"][:8], new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("GUELAGLOU", "", 11)
        pdf.set_text_color(17, 24, 39)
        pdf.multi_cell(0, 6, main, new_x="LMARGIN", new_y="NEXT")
        if lang == "bilingual" and row["original"] and row["original"] != row["traduction"]:
            pdf.set_font("GUELAGLOU", "", 9.5)
            pdf.set_text_color(107, 114, 128)
            pdf.multi_cell(0, 5, row["original"], new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2.5)
    pdf.output(str(path))
    return path


def _write_pdf_image(path, rows, lang, title, target):
    """PDF A4 dessine avec Pillow (toutes les ecritures : latin, arabe, chinois, devanagari...).
    Le texte est une image : il s'imprime et se lit partout, mais ne se selectionne pas."""
    from PIL import Image, ImageDraw, ImageFont
    dpi = 150
    W, H = int(8.27 * dpi), int(11.69 * dpi)
    margin = int(0.7 * dpi)
    font_path = ev.find_font("segoeui.ttf", target) or ev.find_font("arial.ttf")
    bold_path = ev.find_font("segoeuib.ttf", target) or font_path
    body = ImageFont.truetype(font_path, 22)
    small = ImageFont.truetype(font_path, 18)
    head = ImageFont.truetype(bold_path, 36)
    pages, page, draw, y = [], None, None, 0

    def new_page():
        nonlocal page, draw, y
        page = Image.new("RGB", (W, H), "white")
        draw = ImageDraw.Draw(page)
        y = margin
        pages.append(page)

    def wrap(text, font, width):
        lines = []
        for paragraph in text.split("\n"):
            words, line = paragraph.split(" "), ""
            for word in words:
                trial = f"{line} {word}".strip()
                if draw.textlength(trial, font=font) <= width:
                    line = trial
                else:
                    if line:
                        lines.append(line)
                    while draw.textlength(word, font=font) > width and len(word) > 1:   # langues sans espaces
                        cut = len(word)
                        while cut > 1 and draw.textlength(word[:cut], font=font) > width:
                            cut -= 1
                        lines.append(word[:cut])
                        word = word[cut:]
                    line = word
            lines.append(line)
        return lines
    new_page()
    draw.text((margin, y), title, font=head, fill=(17, 24, 39))
    y += 70
    for row in rows:
        main = row["original"] if lang == "original" else row["traduction"]
        block = [(f"{row['debut'][:8]}", small, (107, 114, 128))]
        block += [(line, body, (17, 24, 39)) for line in wrap(main, body, W - 2 * margin)]
        if lang == "bilingual" and row["original"] and row["original"] != row["traduction"]:
            block += [(line, small, (107, 114, 128)) for line in wrap(row["original"], small, W - 2 * margin)]
        needed = sum(34 if f is body else 28 for _, f, _ in block) + 14
        if y + needed > H - margin:
            new_page()
        for text, font, color in block:
            draw.text((margin, y), text, font=font, fill=color)
            y += 34 if font is body else 28
        y += 14
    pages[0].save(str(path), "PDF", resolution=dpi, save_all=True, append_images=pages[1:])
    return path


# ------------------------------------------------------------------ audio

def _audio_frames(source_path, track, start, end):
    """Generateur : morceaux (canaux, n) float32 a 48 kHz stereo du son d'origine, de start a end."""
    import av
    with av.open(str(source_path)) as container:
        if not container.streams.audio:
            return
        stream = container.streams.audio[min(track, len(container.streams.audio) - 1)]
        if start:
            container.seek(int(start * 1_000_000), backward=True)
        resampler = av.AudioResampler(format="fltp", layout="stereo", rate=48000)
        first = None
        for frame in container.decode(stream):
            t = float(frame.time or 0.0)
            if end is not None and t >= end:
                break
            frame.pts = None
            for converted in resampler.resample(frame):
                data = converted.to_ndarray()
                if first is None:
                    first = t
                    skip = int(max(0.0, (start or 0.0) - t) * 48000)
                    data = data[:, skip:]
                yield data
        for converted in resampler.resample(None):
            yield converted.to_ndarray()


def write_audio(path, fmt, source_path, track=0, start=None, end=None, mode="original", dub=None, duration=None,
                bitrate=192_000, rate=48000, channels=2, progress=None, cancel=None, pause=None):
    """Fichier audio : son d'origine, voix traduite seule, ou melange."""
    import av
    import numpy as np
    codec_key, muxer = AUDIO_FORMAT_CODEC[fmt]
    codec, sample_fmt = AUDIO_CODECS[codec_key]
    if codec == "libopus":
        rate = 48000
    layout = "stereo" if channels == 2 else "mono"
    total = (end if end is not None else duration or 0.0) - (start or 0.0)
    path = Path(path)
    out = av.open(str(path), "w", format=muxer)
    _mention_timbre(out, dub)                         # Phase 4 : « Voix reproduite par GUELAGLOU »
    try:
        stream = out.add_stream(codec, rate=rate, layout=layout)
        if codec_key not in ("pcm", "flac"):
            stream.bit_rate = bitrate
        resampler = av.AudioResampler(format=sample_fmt, layout=layout, rate=rate)
        position = 0
        offset = int((start or 0.0) * 48000)

        def emit(chunk):
            nonlocal position
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk.astype(np.float32)), format="fltp", layout="stereo")
            frame.sample_rate = 48000
            frame.pts = None
            for converted in resampler.resample(frame):
                for packet in stream.encode(converted):
                    out.mux(packet)
            position += chunk.shape[1]
            if progress and total:
                progress(min(0.99, position / 48000 / total))
        if mode == "dub_only":
            count = int(max(total, 0.5) * 48000)
            done = 0
            while done < count:
                _wait(pause, cancel)
                n = min(48000, count - done)
                voice = dub.voice(offset + done, n)
                emit(np.vstack([voice, voice]))
                done += n
        else:
            for chunk in _audio_frames(source_path, track, start, end):
                _wait(pause, cancel)
                if dub is not None:
                    chunk = dub.mix(chunk, offset + position)
                emit(chunk)
        for converted in resampler.resample(None):
            for packet in stream.encode(converted):
                out.mux(packet)
        for packet in stream.encode():
            out.mux(packet)
        out.close()
        out = None
    finally:
        if out is not None:
            try:
                out.close()
            except Exception:
                pass
    return path


# ------------------------------------------------------------------ video

def open_video_encoder(out, job, w, h, fps, notes, progress):
    """Ajoute le flux video avec le meilleur encodeur qui marche ; repli automatique (et signale)."""
    codec = job.get("codec", "h264")
    tried = CAPS.best(codec, job.get("engine", "auto"), w, h)
    if codec not in ("gif",):
        tried += [(n, e) for n, e in CAPS.best("h264", "auto", w, h) if (n, e) not in tried]
        tried.append(("mpeg4", "cpu"))
    rate = Fraction(fps).limit_denominator(1001) if fps else Fraction(25)
    for index, (name, engine) in enumerate(tried):
        if _try_encoder(name, min(w, 7680), min(h, 4320)) is not None and name != "gif":
            continue
        options, bitrate = encoder_options(name, job.get("quality", "high"), w, h, float(fps), job.get("bitrate"), job.get("crf"))
        try:
            stream = out.add_stream(name, rate=rate, options=options)
            stream.width, stream.height, stream.pix_fmt = w, h, PIX.get(name, "yuv420p")
            if bitrate:
                stream.bit_rate = int(bitrate)
            stream.time_base = 1 / rate
            stream.codec_context.time_base = 1 / rate
            if index > 0:
                notes.append(f"Le moteur demandé n'a pas accepté ce format : GUELAGLOU a utilisé {ENGINES.get(engine, engine)} ({name}).")
            return stream, name, engine
        except Exception as error:
            notes.append(f"{name} refusé : {error}")
            continue
    raise RuntimeError("Aucun encodeur vidéo ne fonctionne pour ce format sur cet ordinateur.")


def run_job(job, progress=None, cancel=None, pause=None):
    """Execute une sortie. job : dict (voir centre_export.make_job). progress(etape, fraction, infos).
    Renvoie un dict de resultat (chemin, taille, duree, resolution, encodeur, temps, remarques)."""
    cancel = cancel or threading.Event()
    progress = progress or (lambda *a, **k: None)
    started = time.monotonic()
    notes = []
    kind = job["kind"]
    fmt = job["format"]
    items = job.get("items") or []
    start, end = job.get("range") or (None, None)
    destination = Path(job["destination"])
    temporary = destination.with_name(destination.stem + ".en-cours" + destination.suffix)
    target = job.get("target")
    lang = job.get("subs_lang", "translation")
    progress("prepare", 0.0, {})
    if kind in ("video", "audio") and str(job.get("video", "")).lower().endswith(".lien"):
        # video en ligne : copie temporaire pour l'export (effacee a la fin par le centre d'exportation)
        import source_lien
        job = dict(job, video=str(source_lien.local_copy(job["video"],
                                                         progress=lambda f, sp, eta: progress("prepare", f * 0.95, {}),
                                                         cancel=cancel)))
    if job.get("translate_to"):
        progress("translate", 0.0, {})
        items = translate_items(items, job.get("language"), job["translate_to"],
                                progress=lambda f: progress("translate", f, {}), cancel=cancel)
        target = job["translate_to"]
    selection = _clip_items(_source_items(items, lang if lang != "bilingual" else "translation"), start, end)
    if kind in ("subtitles", "transcript"):
        # Phase 3 (24/12/2026) : reglage « Activé + noms dans les exports » -> « Nom : » devant le texte quand la
        # personne qui parle change (fichiers texte et sous-titres seulement, jamais incruste dans la video).
        try:
            import locuteurs
            if locuteurs.names_in_exports() and any(i.get("locuteur") is not None for i in selection):
                selection = locuteurs.with_names(selection)
        except Exception:
            pass
    progress("prepare", 1.0, {})
    try:
        if kind == "subtitles":
            progress("subs", 0.5, {})
            write_subtitles(temporary, selection, fmt, job.get("style"), job.get("size") or (1920, 1080), target,
                            job.get("language"), bilingual=lang == "bilingual")
            progress("subs", 1.0, {})
        elif kind == "transcript":
            progress("write", 0.5, {})
            write_transcript(temporary, selection, fmt, lang, job.get("title", "Transcription"), job.get("language"), target)
            progress("write", 1.0, {})
        elif kind == "audio":
            dub = None
            if job.get("audio") in ("dub_only", "dub_bg", "dub_replace", "dub_mix", "dub_music"):
                dub = _build_dub(job, items, target, progress, cancel)
            progress("audio", 0.0, {})
            write_audio(temporary, fmt, job["video"], job.get("track", 0), start, end,
                        "dub_only" if job.get("audio") == "dub_only" else "original", dub, job.get("duration"),
                        job.get("audio_bitrate", 192_000), job.get("sample_rate") or 48000, job.get("channels", 2),
                        progress=lambda f: progress("audio", f, {}), cancel=cancel, pause=pause)
            progress("audio", 1.0, {})
        else:
            _render_video(job, selection, target, temporary, progress, cancel, pause, notes)
        progress("finalise", 0.3, {})
        if not temporary.exists() or temporary.stat().st_size == 0:
            raise RuntimeError("Le fichier n'a pas été créé.")
        info = verify(temporary, kind, fmt)
        os.replace(temporary, destination)
        try:
            import sous_titres_video
            sous_titres_video.register_written([destination])      # jamais repris comme « vrais » sous-titres
        except Exception:
            pass
        progress("finalise", 1.0, {})
    except BaseException:
        try:
            if temporary.exists():
                temporary.unlink()
        except OSError:
            pass
        raise
    result = {"path": str(destination), "kind": kind, "format": fmt, "bytes": destination.stat().st_size,
              "elapsed": time.monotonic() - started, "notes": notes, "language": target}
    result.update(info)
    if kind == "video":
        result.update({"encoder": job.get("_encoder"), "engine": job.get("_engine"), "quality": job.get("quality")})
    return result


def _mention_timbre(out, dub):
    """Phase 4 (26/12/2026) : un fichier dont le doublage garde la voix d'origine (OpenVoice) le dit dans ses
    informations (champ « commentaire », visible dans Proprietes > Details sous Windows)."""
    if dub is not None and getattr(dub, "timbre", False):
        try:
            import timbre_voix
            out.metadata["comment"] = getattr(dub, "timbre_mention", timbre_voix.MENTION)
        except Exception:
            pass


def _build_dub(job, items, target, progress, cancel):
    import doublage
    progress("dub", 0.0, {})
    mode = {"dub_bg": "fond", "dub_replace": "remplacer", "dub_mix": "ensemble", "dub_only": "remplacer",
            "dub_music": "musique"}[job["audio"]]
    a, b = job.get("range") or (None, None)
    background = None
    if mode == "musique":
        # Phase 2 : musique sans la voix d'origine (Demucs), pour le passage exporte seulement (deja faite : relue).
        background = doublage.prepare_background(job["video"], job.get("track", 0), a, b,
                                                 progress=lambda f, t: progress("dub", f * 0.5, {"texte": t}),
                                                 cancel=cancel)
    if a is not None or b is not None:
        # extrait seulement (ou previsualisation) : on ne fait parler que les phrases de ce passage,
        # plus la suivante (elle fixe le temps disponible pour la derniere). Avant : toute la video etait doublee.
        a = a or 0.0
        b = b if b is not None else float("inf")
        ordered = sorted(items or [], key=lambda i: float(i["start"]))
        keep = [i for i in ordered if float(i.get("end", i["start"])) > a and float(i["start"]) < b]
        after = [i for i in ordered if float(i["start"]) >= b][:1]
        items = keep + after
    share = 0.5 if background is not None else 0.0          # part de la barre deja prise par la separation
    track = doublage.build_track(items, target, mode, cancel=cancel, background=background, video=job["video"],
                                 progress=lambda f, t: progress("dub", share + f * (1 - share), {"texte": t}))
    progress("dub", 1.0, {})
    return track


def verify(path, kind, fmt):
    """Verifie que le fichier est lisible et complet ; renvoie duree / resolution reelles."""
    info = {}
    if kind in ("video", "audio"):
        import av
        with av.open(str(path)) as container:
            duration = container.duration / 1_000_000 if container.duration else 0.0
            if container.streams.video:
                stream = container.streams.video[0]
                info["resolution"] = (stream.codec_context.width, stream.codec_context.height)
                count = 0
                for _frame in container.decode(stream):
                    count += 1
                    if count >= 2:
                        break
                if count == 0:
                    raise RuntimeError("La vidéo écrite ne contient aucune image lisible.")
            elif kind == "video":
                raise RuntimeError("Aucune image dans le fichier écrit.")
            if kind == "audio" and not container.streams.audio:
                raise RuntimeError("Aucun son dans le fichier écrit.")
            info["duration"] = duration
    elif fmt == "json":
        json.loads(Path(path).read_text(encoding="utf-8"))
    elif fmt in ("docx", "xlsx"):
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Le document écrit est abîmé.")
    elif fmt == "pdf":
        if not Path(path).read_bytes()[:5] == b"%PDF-":
            raise RuntimeError("Le PDF écrit est abîmé.")
    return info


def _render_video(job, items, target, temporary, progress, cancel, pause, notes):
    import av
    import numpy as np
    fmt = job["format"]
    video = job["video"]
    start, end = job.get("range") or (None, None)
    source = av.open(str(video))
    out = None
    try:
        vin = source.streams.video[0]
        vin.thread_type = "AUTO"
        ain = None
        if source.streams.audio:
            ain = source.streams.audio[min(job.get("track", 0), len(source.streams.audio) - 1)]
        src_fps = float(vin.average_rate or vin.guessed_rate or 25)
        total = (source.duration / 1_000_000) if source.duration else float(vin.duration * vin.time_base) if vin.duration else 0
        a = start or 0.0
        b = min(end, total) if end else total
        span = max(0.1, b - a)
        with av.open(str(video)) as probe:
            first = next(probe.decode(video=0))
            rotation = ev.rotation_of(first, probe.streams.video[0])
            src_h, src_w = first.to_ndarray(format="rgb24").shape[:2]
        if rotation % 2:
            src_w, src_h = src_h, src_w
        W, H = job.get("size") or (src_w - src_w % 2, src_h - src_h % 2)
        W, H = rf.even(W), rf.even(H)
        fps = float(job.get("fps") or src_fps)
        if fmt == "gif":
            fps = min(fps, float(job.get("fps") or 15))
            if W > 960 or H > 960:
                k = 960 / max(W, H)
                W, H = rf.even(W * k), rf.even(H * k)
                notes.append(f"GIF limité à {W} × {H} pour rester léger.")
        framing = dict(job.get("framing") or {"mode": "fit"})
        mode = framing.pop("mode", "fit")
        progress("format", 0.0, {})
        if mode == "smart":
            progress("analyse", 0.0, {})
            tracker = rf.SubjectTracker().analyse(video, lambda f: progress("analyse", f, {}), cancel, a, b)
            framing["track"] = tracker
            progress("analyse", 1.0, {})
        framer = rf.Framer(src_w, src_h, W, H, mode, framing)
        progress("format", 1.0, {})
        renderer = cues = None
        if job.get("subs") in ("burn",) and items:
            progress("subs", 0.0, {})
            style = dict(job.get("style") or {})
            if job.get("subs_lang") == "bilingual":
                style["layout"] = "bilingue"
            safe = rf.SAFE_ZONES.get(job.get("safe")) if job.get("safe") else None
            content = framer.content_box() if mode in ("fit", "blur", "color", "gradient") else None
            style, margins = rf.text_layout(ev.full_style(style), W, H, safe, job.get("auto_text", True), content)
            renderer = ev.SubtitleRenderer(style, W, H, target, job.get("language"), margins)
            cues = ev.build_cues(items, style, W, H, target, job.get("language"))
            progress("subs", 1.0, {})
        dub = None
        audio_mode = job.get("audio", "original") if fmt != "gif" else "none"
        if audio_mode.startswith("dub"):
            dub = _build_dub(job, job.get("items") if not job.get("translate_to") else items, target, progress, cancel)
        if fmt == "gif":
            return _render_gif(job, source, vin, rotation, framer, renderer, cues, a, b, fps, W, H, temporary,
                               progress, cancel, pause, notes)
        progress("optimise", 0.5, {})
        out = av.open(str(temporary), "w", format=MUXERS[fmt])
        _mention_timbre(out, dub)                     # Phase 4 : « Voix reproduite par GUELAGLOU »
        vout, name, engine = open_video_encoder(out, job, W, H, fps, notes, progress)
        job["_encoder"], job["_engine"] = name, engine
        progress("optimise", 1.0, {"encodeur": name})
        # audio de sortie
        aout = resampler = None
        acodec = job.get("audio_codec") or CONTAINER_AUDIO.get(fmt)
        if audio_mode != "none" and (ain is not None or dub is not None) and acodec:
            codec, sample_fmt = AUDIO_CODECS[acodec]
            arate = 48000 if acodec == "opus" else int(job.get("sample_rate") or 48000)
            layout = "mono" if job.get("channels") == 1 else "stereo"
            aout = out.add_stream(codec, rate=arate, layout=layout)
            if acodec not in ("flac", "pcm"):
                aout.bit_rate = int(job.get("audio_bitrate", 192_000))
            resampler = av.AudioResampler(format=sample_fmt, layout=layout, rate=arate)
        # piste de sous-titres desactivable : un fichier .srt / .vtt temporaire est lu par FFmpeg puis recopie
        # tel quel comme piste (sans re-encodage). MP4 / MOV : fichier .srt place a cote (piste non prise en charge).
        sub_stream = sub_input = None
        if job.get("subs") == "soft" and items:
            if fmt in ("mkv", "webm"):
                side = temporary.with_suffix(".srt" if fmt == "mkv" else ".vtt")
                write_subtitles(side, items, "srt" if fmt == "mkv" else "vtt")
                try:
                    sub_input = av.open(str(side))
                    sub_stream = out.add_stream_from_template(sub_input.streams.subtitles[0])
                    sub_stream.metadata["title"] = "Sous-titres GUELAGLOU"
                    if job.get("target"):
                        sub_stream.metadata["language"] = job["target"]
                except Exception as error:
                    notes.append(f"Piste de sous-titres impossible ({error}) : fichier .srt fourni à côté.")
                    sub_stream = None
            else:
                side = Path(job["destination"]).with_suffix(".srt")
                write_subtitles(side, items, "srt")
                notes.append(f"Le format {fmt.upper()} ne garde pas bien une piste de sous-titres : "
                             f"le fichier {side.name} est enregistré à côté (choisissez MKV pour une piste intégrée).")
        if a:
            source.seek(int(a * 1_000_000), backward=True)
        streams = [vin] + ([ain] if ain is not None else [])
        next_out, frame_index = 0.0, 0
        step = 1.0 / fps
        last_report, written_t0 = -1.0, time.monotonic()
        audio_pos = 0
        pending_audio = []

        def write_audio_chunk(chunk):
            nonlocal audio_pos
            if dub is not None:
                chunk = dub.mix(chunk, int(a * 48000) + audio_pos) if ain is not None or audio_mode != "dub_replace" else chunk
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk.astype(np.float32)), format="fltp", layout="stereo")
            frame.sample_rate = 48000
            frame.pts = None
            audio_pos += chunk.shape[1]
            for converted in resampler.resample(frame):
                encode_audio(converted)

        apts = [0]

        def encode_audio(converted):
            """Horodatage explicite (FLAC, PCM dans MKV en ont besoin), puis encodage."""
            if converted is not None:
                converted.pts = apts[0]
                converted.time_base = Fraction(1, converted.sample_rate)
                apts[0] += converted.samples
            for packet in aout.encode(converted):
                out.mux(packet)
        audio_resampler = av.AudioResampler(format="fltp", layout="stereo", rate=48000) if aout is not None and ain is not None else None
        for packet in source.demux(*streams):
            _wait(pause, cancel)
            if packet.stream is ain:
                if aout is None:
                    continue
                for frame in packet.decode():
                    t = float(frame.time or 0.0)
                    if t < a - 0.5 or t >= b:
                        continue
                    frame.pts = None
                    for converted in audio_resampler.resample(frame):
                        data = converted.to_ndarray()
                        if audio_pos == 0 and t < a:
                            data = data[:, int((a - t) * 48000):]
                        if data.shape[1]:
                            write_audio_chunk(data)
                continue
            for frame in packet.decode():
                t = float(frame.time) if frame.time is not None else 0.0
                if t < a - 0.5 / src_fps:
                    continue
                if t >= b:
                    break
                rel = t - a
                if rel + 0.5 / src_fps < next_out:
                    continue                     # image en trop (frequence de sortie plus basse)
                image = frame.to_ndarray(format="rgb24")
                if rotation:
                    image = np.rot90(image, rotation)
                image = framer.apply(np.ascontiguousarray(image), t)
                if renderer is not None:
                    index = ev.cue_at(cues, rel)
                    if index is not None:
                        image = renderer.compose(np.array(image, copy=True), cues[index], rel)
                vf = av.VideoFrame.from_ndarray(np.ascontiguousarray(image), format="rgb24").reformat(format=vout.pix_fmt)
                while next_out <= rel + 0.5 / src_fps:   # repete l'image si la frequence de sortie est plus haute
                    vf.pts = frame_index
                    for encoded in vout.encode(vf):
                        out.mux(encoded)
                    frame_index += 1
                    next_out = frame_index * step
                if rel - last_report >= 0.4:
                    last_report = rel
                    elapsed = time.monotonic() - written_t0
                    speed = rel / elapsed if elapsed > 0 else 0
                    progress("encode", min(0.999, rel / span),
                             {"fps": frame_index / elapsed if elapsed else 0, "vitesse": speed,
                              "taille": temporary.stat().st_size if temporary.exists() else 0,
                              "reste": (span - rel) / speed if speed > 0 else None, "encodeur": name})
            else:
                continue
            break
        for encoded in vout.encode():
            out.mux(encoded)
        if aout is not None:
            if ain is None and dub is not None:
                # video sans son : la voix seule sur toute la duree
                count = int(span * 48000)
                while audio_pos < count:
                    _wait(pause, cancel)
                    n = min(48000, count - audio_pos)
                    voice = dub.voice(int(a * 48000) + audio_pos, n)
                    write_audio_chunk(np.vstack([voice, voice]))
            elif audio_resampler is not None:
                for converted in audio_resampler.resample(None):
                    write_audio_chunk(converted.to_ndarray())
            for converted in resampler.resample(None):
                encode_audio(converted)
            encode_audio(None)
        if sub_stream is not None:
            for packet in sub_input.demux(sub_input.streams.subtitles[0]):
                if packet.dts is None:
                    continue
                packet.stream = sub_stream
                out.mux(packet)
            sub_input.close()
            try:
                side.unlink()
            except OSError:
                pass
        out.close()
        out = None
        progress("encode", 1.0, {})
    finally:
        if out is not None:
            try:
                out.close()
            except Exception:
                pass
        source.close()


def _mux_soft_subs(out, stream, items, fmt):
    """Ecrit les sous-titres comme une piste que le lecteur peut activer ou desactiver."""
    import av
    for item in items:
        text = item.get("translation") or ""
        if not text:
            continue
        data = text.encode("utf-8")
        if fmt in ("mp4", "mov"):
            data = len(data).to_bytes(2, "big") + data      # format mov_text : longueur sur 2 octets + texte
        packet = av.Packet(data)
        packet.stream = stream
        packet.pts = packet.dts = int(item["start"] * 1000)
        packet.duration = max(1, int((item["end"] - item["start"]) * 1000))
        packet.time_base = Fraction(1, 1000)
        out.mux(packet)


def _render_gif(job, source, vin, rotation, framer, renderer, cues, a, b, fps, W, H, temporary, progress, cancel, pause, notes):
    """GIF anime : images reduites, palette adaptee a chaque image (Pillow)."""
    import numpy as np
    from PIL import Image
    if b - a > 60:
        b = a + 60
        notes.append("GIF limité aux 60 premières secondes de la sélection.")
    frames, next_out, step = [], 0.0, 1.0 / fps
    if a:
        source.seek(int(a * 1_000_000), backward=True)
    for frame in source.decode(vin):
        _wait(pause, cancel)
        t = float(frame.time or 0.0)
        if t < a:
            continue
        if t >= b:
            break
        rel = t - a
        if rel < next_out:
            continue
        image = frame.to_ndarray(format="rgb24")
        if rotation:
            image = np.rot90(image, rotation)
        image = framer.apply(np.ascontiguousarray(image), t)
        if renderer is not None:
            index = ev.cue_at(cues, rel)
            if index is not None:
                image = renderer.compose(np.array(image, copy=True), cues[index], rel)
        frames.append(Image.fromarray(image).quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
        next_out += step
        progress("encode", min(0.95, rel / max(0.1, b - a)), {"fps": 0, "encodeur": "gif"})
    if not frames:
        raise RuntimeError("Aucune image pour le GIF.")
    progress("write", 0.5, {})
    frames[0].save(str(temporary), "GIF", save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0,
                   optimize=False)
    job["_encoder"], job["_engine"] = "gif (Pillow)", "cpu"
    progress("encode", 1.0, {})
