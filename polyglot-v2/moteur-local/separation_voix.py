# GUIDE -- separation de la VOIX et de la MUSIQUE avec Demucs (Phase 2, 18/12/2026).
#  - Modele : htdemucs de Meta (licence MIT, environ 80 Mo), installe par INSTALLER_SEPARATION_VOIX.cmd dans
#    models/demucs. Il separe chaque son en 4 pistes (voix, batterie, basse, autres) ; GUELAGLOU garde
#    « voix » et « tout le reste » (musique + bruits = son d'origine moins la voix).
#  - Carte NVIDIA utilisee si torch la voit (environ 20 fois plus rapide) ; sinon le processeur (lent :
#    compter a peu pres la duree de la video sur un ordinateur moyen).
#  - separate(audio)   : (voix, musique) d'un son stereo 44,1 kHz, calcule par morceaux de BLOCK secondes
#                        (avec PAD secondes de contexte de chaque cote) : la memoire reste petite.
#  - background(video) : pour le doublage « Remplacer la voix, garder la musique » : decode le son de la video,
#                        separe, et garde la musique sans voix sur le disque (cache_separation/, les KEEP_CACHE
#                        dernieres separations seulement). Renvoie un Background lu par doublage.DubTrack.mix().
#  - voice_16k(audio)  : mode chant de GUELAGLOU Video : la voix seule, prete pour Whisper (16 kHz mono).
# Tout marche hors ligne une fois le modele installe. Sans Demucs, GUELAGLOU fonctionne comme avant.
"""Separation voix / musique (Demucs htdemucs, MIT)."""
import hashlib
import json
import os
import shutil
import sys
import threading
import types
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
MODELS = ENGINE / "models" / "demucs"          # dossier torch.hub : checkpoints/955717e8-8726e21a.th
CACHE = ENGINE / "cache_separation"
PREF = ROOT / "glou_voix.json"                 # meme fichier que voix_genre.py (cle « isoler_voix_chant »)
MODEL_NAME = "htdemucs"
CHECKPOINT_PREFIX = "955717e8"                 # signature du modele htdemucs (demucs/remote/files.txt)
SR = 44100                                     # frequence de travail de Demucs
OUT_RATE = 48000                               # frequence de la piste de doublage (doublage.RATE)
BLOCK = 30.0                                   # secondes separees d'un coup
PAD = 2.0                                      # contexte ajoute de chaque cote d'un morceau (evite les raccords)
KEEP_CACHE = 3                                 # separations gardees sur le disque

_MODEL = {}
_LOCK = threading.Lock()


# ---------------------------------------------------------------- installation et reglage
def installed():
    """Vrai si le paquet demucs ET le modele htdemucs sont presents (aucun telechargement ici)."""
    import importlib.util
    if importlib.util.find_spec("demucs") is None:
        return False
    return any((MODELS / "checkpoints").glob(CHECKPOINT_PREFIX + "*.th"))


def chant_setting():
    """Reglage « isoler la voix en mode chant » : « auto » (seulement avec une carte NVIDIA), « oui » ou « non »."""
    try:
        value = json.loads(PREF.read_text(encoding="utf-8")).get("isoler_voix_chant", "auto")
        return value if value in ("auto", "oui", "non") else "auto"
    except (OSError, ValueError, AttributeError):
        return "auto"


def set_chant_setting(value):
    if value not in ("auto", "oui", "non"):
        raise ValueError(value)
    try:
        data = json.loads(PREF.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["isoler_voix_chant"] = value
    tmp = PREF.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(PREF)


def use_for_song():
    """Faut-il isoler la voix avant d'ecouter un chant ? (installe + reglage ; « auto » = carte NVIDIA seulement)."""
    setting = chant_setting()
    if setting == "non" or not installed():
        return False
    if setting == "oui":
        return True
    try:
        import capacite
        return capacite.cuda()
    except Exception:
        return False


# ---------------------------------------------------------------- modele
def _torchaudio_or_stub():
    """openunmix (utilise par Demucs) importe torchaudio sans s'en servir pour la separation. S'il manque
    (version de torch pour carte NVIDIA sans torchaudio assorti), un module vide le remplace."""
    try:
        import torchaudio  # noqa: F401
    except Exception:
        for name in [n for n in sys.modules if n == "torchaudio" or n.startswith("torchaudio.")]:
            del sys.modules[name]

        class Absent(types.ModuleType):
            def __getattr__(self, name):
                if name.startswith("__"):
                    raise AttributeError(name)
                return Absent(f"{self.__name__}.{name}")

            def __call__(self, *args, **kwargs):
                raise RuntimeError("torchaudio n'est pas installé")
        sys.modules["torchaudio"] = Absent("torchaudio")


def load():
    """Charge htdemucs une seule fois (carte NVIDIA si possible). Renvoie (modele, appareil)."""
    with _LOCK:
        if "model" in _MODEL:
            return _MODEL["model"], _MODEL["device"]
        if not installed():
            raise RuntimeError("Séparation des voix non installée : double-cliquez sur "
                               "moteur-local\\INSTALLER_SEPARATION_VOIX.cmd (Internet une fois).")
        _torchaudio_or_stub()
        import torch
        torch.hub.set_dir(str(MODELS))         # le modele est cherche dans models/demucs (aucun telechargement)
        from demucs.pretrained import get_model
        model = get_model(MODEL_NAME)
        model.eval()
        device = "cpu"
        if torch.cuda.is_available():
            try:
                model.to("cuda")
                device = "cuda"
            except Exception:
                model.to("cpu")
        if device == "cpu":
            torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))   # un coeur reste libre pour la lecture
        _MODEL.update(model=model, device=device)
        return model, device


def device_label():
    try:
        return "carte NVIDIA" if load()[1] == "cuda" else "processeur"
    except Exception:
        return "indisponible"


# ---------------------------------------------------------------- separation
def separate(audio, progress=None, cancel=None):
    """audio : tableau (2, n) float32 a 44,1 kHz. Renvoie (voix, musique), memes dimensions.
    progress(fraction) est appele apres chaque morceau ; cancel (threading.Event) arrete proprement."""
    import torch
    from demucs.apply import apply_model
    model, device = load()
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = np.stack([audio, audio])
    n = audio.shape[1]
    vocals = np.zeros_like(audio)
    index = list(model.sources).index("vocals")
    block, pad = int(BLOCK * SR), int(PAD * SR)
    pos = 0
    while pos < n:
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Séparation des voix annulée")
        a, b = max(0, pos - pad), min(n, pos + block + pad)
        piece = torch.from_numpy(np.ascontiguousarray(audio[:, a:b]))
        reference = piece.mean(0)
        mean, std = reference.mean(), reference.std() + 1e-8      # meme normalisation que demucs/separate.py
        with torch.no_grad():
            out = apply_model(model, ((piece - mean) / std)[None], device=device, shifts=1, split=True,
                              overlap=0.25, progress=False)[0]
        voice = (out[index] * std + mean).cpu().numpy()
        keep = min(block, n - pos)
        vocals[:, pos:pos + keep] = voice[:, pos - a:pos - a + keep]
        pos += block
        if progress:
            progress(min(1.0, pos / n))
    return vocals, audio - vocals


def voice_16k(interleaved):
    """Mode chant : son stereo entrelace 44,1 kHz (float32) -> voix seule, mono 16 kHz pour Whisper."""
    stereo = np.asarray(interleaved, dtype=np.float32).reshape(-1, 2).T
    if stereo.shape[1] < SR // 2:
        return stereo.mean(0)[::3].astype(np.float32)
    vocals, _music = separate(stereo)
    mono = vocals.mean(0)
    mono = np.convolve(mono, np.ones(3, np.float32) / 3, mode="same")          # petit filtre avant de reduire
    count = int(len(mono) * 16000 / SR)
    return np.interp(np.linspace(0, len(mono) - 1, count), np.arange(len(mono)), mono).astype(np.float32)


# ---------------------------------------------------------------- doublage : musique sans voix d'une video
class Background:
    """Musique et bruits sans la voix, gardes sur le disque (int16, 44,1 kHz stereo) ; lus a 48 kHz."""

    def __init__(self, folder):
        info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
        self.first = float(info["debut"])             # temps (s) du premier echantillon
        self.count = int(info["echantillons"])
        self.data = np.memmap(folder / "musique.raw", dtype=np.int16, mode="r", shape=(self.count, 2)) \
            if self.count else np.zeros((0, 2), np.int16)

    def read(self, start, count, channels=2, fallback=None):
        """Musique de start a start+count (echantillons a 48 kHz depuis le debut de la video), forme (canaux, count).
        La ou rien n'a ete separe, fallback (le son d'origine) est rendu tel quel."""
        out = np.array(fallback, dtype=np.float32, copy=True) if fallback is not None \
            else np.zeros((channels, count), np.float32)
        if self.count < 2:
            return out
        pos = (start + np.arange(count)) / OUT_RATE * SR - self.first * SR
        valid = (pos >= 0) & (pos <= self.count - 1)
        if not valid.any():
            return out
        lo = int(np.floor(pos[valid][0]))
        hi = min(self.count, int(np.ceil(pos[valid][-1])) + 1)
        part = self.data[lo:hi].astype(np.float32) / 32768.0
        grid = np.arange(hi - lo)
        for ch in range(out.shape[0]):
            out[ch, valid] = np.interp(pos[valid] - lo, grid, part[:, min(ch, 1)])
        return out


def _key(video, track, start, end):
    try:
        stat = os.stat(video)
        stamp = f"{stat.st_size}|{stat.st_mtime_ns}"
    except OSError:
        stamp = ""
    text = f"{video}|{stamp}|{track}|{start}|{end}|{MODEL_NAME}"
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _clean(keep):
    """Ne garde que les KEEP_CACHE separations les plus recentes (dossier cache_separation de GUELAGLOU)."""
    try:
        folders = sorted((p for p in CACHE.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return
    for folder in folders[KEEP_CACHE:]:
        if folder != keep:
            shutil.rmtree(folder, ignore_errors=True)


def _decode(video, track, start, end, path, cancel=None):
    """Decode le son (start..end) en stereo 44,1 kHz int16 dans le fichier path. Renvoie (debut reel, echantillons)."""
    import av
    count, first = 0, None
    with av.open(str(video)) as container, open(path, "wb") as raw:
        streams = container.streams.audio
        if not streams:
            return float(start or 0.0), 0
        stream = streams[min(int(track or 0), len(streams) - 1)]
        if start:
            container.seek(int(start * 1_000_000), backward=True)
        resampler = av.AudioResampler(format="s16", layout="stereo", rate=SR)

        def write(frames):
            nonlocal count
            for out in frames:
                data = out.to_ndarray().reshape(-1, 2)
                raw.write(data.astype(np.int16).tobytes())
                count += len(data)
        for frame in container.decode(stream):
            if cancel is not None and cancel.is_set():
                raise InterruptedError("Séparation des voix annulée")
            if frame.time is None:
                continue
            if first is None:
                first = float(frame.time)
            if end is not None and frame.time >= end:
                break
            write(resampler.resample(frame))
        write(resampler.resample(None))
    return (first if first is not None else float(start or 0.0)), count


def background(video, track=0, start=None, end=None, progress=None, cancel=None):
    """Musique sans voix de la video (passage start..end, en secondes ; None = du debut / jusqu'a la fin).
    Deja calculee pour ce fichier et ce passage : relue tout de suite. progress(fraction, texte)."""
    progress = progress or (lambda *_: None)
    # un peu de marge autour du passage : les fondus de debut et de fin de phrase tombent dans la musique separee
    start = max(0.0, float(start) - 1.0) if start else None
    end = float(end) + 1.0 if end not in (None, float("inf")) else None
    folder = CACHE / _key(video, track, start, end)
    if (folder / "info.json").is_file():
        os.utime(folder)
        progress(1.0, "Séparation voix / musique : déjà faite")
        return Background(folder)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        progress(0.0, "Séparation voix / musique : lecture du son…")
        first, count = _decode(video, track, start, end, folder / "origine.raw", cancel)
        progress(0.08, f"Séparation voix / musique ({device_label()})…")
        source = np.memmap(folder / "origine.raw", dtype=np.int16, mode="r", shape=(count, 2)) if count else None
        music = np.memmap(folder / "musique.raw", dtype=np.int16, mode="w+", shape=(max(count, 1), 2))
        step = int(BLOCK * SR) * 4                     # 2 minutes lues a la fois (memoire limitee)
        pad = int(PAD * SR)
        pos = 0
        while pos < count:
            a, b = max(0, pos - pad), min(count, pos + step + pad)
            chunk = source[a:b].astype(np.float32).T / 32768.0
            done = pos

            def report(fraction, done=done, size=b - a):
                at = done + fraction * size
                progress(0.08 + 0.92 * min(1.0, at / count), f"Séparation voix / musique : {int(at / SR)} s / "
                                                               f"{int(count / SR)} s ({device_label()})")
            _vocals, rest = separate(chunk, report, cancel)
            keep = min(step, count - pos)
            piece = rest[:, pos - a:pos - a + keep].T
            music[pos:pos + keep] = np.clip(piece * 32768.0, -32768, 32767).astype(np.int16)
            pos += step
        music.flush()
        del music, source
        (folder / "origine.raw").unlink(missing_ok=True)
        (folder / "info.json").write_text(json.dumps({"debut": first, "echantillons": count, "video": str(video),
                                                      "piste": track, "modele": MODEL_NAME}), encoding="utf-8")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    _clean(folder)
    progress(1.0, "Séparation voix / musique : terminée")
    return Background(folder)
