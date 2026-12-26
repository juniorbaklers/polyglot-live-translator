# GUIDE -- Phase 4 (26/12/2026) : GARDER LA VOIX D'ORIGINE au doublage (reproduire le timbre de chaque personne).
#  Principe : GUELAGLOU fabrique la phrase traduite avec ses voix habituelles (Kokoro, Piper ou MMS), puis le
#  « convertisseur de timbre » d'OpenVoice V2 lui donne le timbre de la personne de la video. La langue n'a pas
#  d'importance : cela marche pour toutes les langues qui ont deja une voix dans GUELAGLOU.
#  Outil (accepte par l'utilisateur le 26/12/2026) : OpenVoice V2 (MyShell / MIT / Tsinghua, licence MIT),
#  version ONNX compressee int8 de moonbox-dev/OpenVoiceV2-ONNX (meme licence MIT) : ref_encoder.onnx (0,8 Mo,
#  empreinte du timbre) + converter.onnx (33 Mo, conversion). Fonctionne sur le processeur (onnxruntime deja la).
#  Installation : moteur-local\INSTALLER_TIMBRE_VOIX.cmd (installer_timbre_voix.py), modeles dans models\timbre.
#  Fonctions :
#   - installed()                 : modeles presents ?
#   - reglage() / set_reglage()   : doublage avec la voix d'origine active ou non (glou_video_prefs.json,
#                                   cle « voix_origine », desactive par defaut).
#   - moteur()                    : « auto » (Chatterbox si possible, voir chatterbox_voix.py) ou « openvoice ».
#   - embed(samples, rate)        : empreinte du timbre (vecteur de 256 nombres) d'un son.
#   - convert(samples, rate, src, tgt) : redit le son avec le timbre tgt (src = empreinte du son d'origine,
#                                   None = calculee sur le son lui-meme). Renvoie (echantillons, 22050).
#   - reference(audio_22k, spans) : empreinte d'une personne a partir de ses passages [(debut, fin)] (30 s au plus).
#  Details techniques (identiques au pipeline.py de la version ONNX) : son a 22 050 Hz ; spectre lineaire non
#  centre (bourrage miroir de 384 echantillons, fenetre de Hann periodique de 1024, pas de 256, module
#  sqrt(re^2 + im^2 + 1e-6)) ; bruit gaussien de graine fixe ; tau = 0,3 (fige dans le modele).
#  Usage responsable : a utiliser pour des videos dont on a les droits ou l'accord des personnes ; le fichier
#  exporte porte la mention « Voix reproduite par GUELAGLOU (OpenVoice V2) » dans ses informations.
"""Reproduction du timbre de la voix d'origine (OpenVoice V2, ONNX, hors ligne)."""
import json
import threading
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
MODELS = ENGINE / "models" / "timbre"
REF_ENCODER = MODELS / "ref_encoder.onnx"
CONVERTER = MODELS / "converter.onnx"
PREFS = ROOT / "glou_video_prefs.json"
RATE = 22050
N_FFT, HOP = 1024, 256
REFERENCE_SECONDS = 30.0    # duree maximale de voix d'origine utilisee pour l'empreinte d'une personne
MENTION = "Voix reproduite par GUELAGLOU (OpenVoice V2)"
_LOCK = threading.Lock()
_SESSIONS = {}


def installed():
    return REF_ENCODER.is_file() and CONVERTER.is_file()


def reglage():
    """Doublage avec la voix d'origine ? (desactive par defaut : l'utilisateur l'active en connaissance de cause)"""
    try:
        return bool(json.loads(PREFS.read_text(encoding="utf-8")).get("voix_origine", False)) and installed()
    except (OSError, ValueError, AttributeError):
        return False


def moteur():
    """Moteur de la voix d'origine (Phase 4 bis) : « auto » = Chatterbox quand il est utilisable (installe, carte
    NVIDIA, langue prise en charge), sinon OpenVoice ; « openvoice » = toujours OpenVoice (plus rapide)."""
    try:
        value = json.loads(PREFS.read_text(encoding="utf-8")).get("voix_origine_moteur", "auto")
    except (OSError, ValueError, AttributeError):
        value = "auto"
    return value if value in ("auto", "openvoice") else "auto"


def set_reglage(value, prefs=None, engine=None):
    """Enregistre le reglage dans prefs (dictionnaire de GUELAGLOU Video) s'il est donne, sinon dans le fichier.
    engine : « auto » ou « openvoice » (inchange si None)."""
    target = prefs
    if target is None:
        try:
            target = json.loads(PREFS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            target = {}
    target["voix_origine"] = bool(value)
    if engine in ("auto", "openvoice"):
        target["voix_origine_moteur"] = engine
    if prefs is None:
        PREFS.write_text(json.dumps(target, ensure_ascii=False, indent=1), encoding="utf-8")


def _session(path):
    """Session onnxruntime (chargee une seule fois, sur le processeur)."""
    with _LOCK:
        if path not in _SESSIONS:
            import os
            import onnxruntime as ort
            options = ort.SessionOptions()
            options.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 2) - 1))
            _SESSIONS[path] = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        return _SESSIONS[path]


def resample(samples, rate, target=RATE):
    """Reechantillonnage de bonne qualite avec libswresample (PyAV, deja installe)."""
    samples = np.ascontiguousarray(samples, dtype=np.float32).reshape(-1)
    if rate == target or not len(samples):
        return samples
    import av
    resampler = av.AudioResampler(format="flt", layout="mono", rate=target)
    frame = av.AudioFrame.from_ndarray(samples[None, :], format="flt", layout="mono")
    frame.sample_rate = int(rate)
    out = []
    for item in list(resampler.resample(frame)) + list(resampler.resample(None)):
        out.append(item.to_ndarray().reshape(-1))
    return np.concatenate(out).astype(np.float32) if out else samples


def spectrogram(samples):
    """Spectre lineaire [1, 513, T] du son a 22 050 Hz (meme calcul que la version ONNX d'OpenVoice)."""
    pad = (N_FFT - HOP) // 2
    if len(samples) < N_FFT:
        samples = np.pad(samples, (0, N_FFT - len(samples)))
    padded = np.pad(samples, (pad, pad), mode="reflect")
    window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)   # Hann periodique
    count = 1 + (len(padded) - N_FFT) // HOP
    index = np.arange(N_FFT)[None, :] + HOP * np.arange(count)[:, None]
    spectrum = np.fft.rfft(padded[index] * window[None, :], axis=1)
    magnitude = np.sqrt(spectrum.real ** 2 + spectrum.imag ** 2 + 1e-6)
    return magnitude.T[None, :, :].astype(np.float32)


def embed(samples, rate):
    """Empreinte du timbre [1, 256, 1] d'un son (n'importe quelle frequence)."""
    spec = spectrogram(resample(samples, rate))
    session = _session(REF_ENCODER)
    se = session.run(None, {"spec": np.ascontiguousarray(spec.transpose(0, 2, 1))})[0]
    return np.asarray(se, dtype=np.float32).reshape(1, 256, 1)


def convert(samples, rate, src_se, tgt_se, seed=0):
    """Redit le son avec le timbre tgt_se. src_se None = empreinte calculee sur le son lui-meme.
    Renvoie (echantillons float32, 22050)."""
    audio = resample(samples, rate)
    if not len(audio):
        return audio, RATE
    if src_se is None:
        src_se = embed(audio, RATE)
    spec = spectrogram(audio)
    noise = np.random.default_rng(seed).standard_normal((1, 192, spec.shape[2])).astype(np.float32)
    session = _session(CONVERTER)
    out = session.run(None, {"spec": spec, "noise": noise, "src_se": src_se.astype(np.float32),
                             "tgt_se": tgt_se.astype(np.float32)})[0]
    wav = np.asarray(out, dtype=np.float32).reshape(-1)[:len(audio)]
    return wav, RATE


def reference(audio, spans, rate=RATE):
    """Empreinte d'une personne : ses passages les plus longs [(debut, fin)] en secondes, 30 s au plus,
    mis bout a bout. None s'il n'y a pas assez de voix (moins de 3 s)."""
    pieces, total = [], 0.0
    for start, end in sorted(spans, key=lambda s: s[1] - s[0], reverse=True):
        if total >= REFERENCE_SECONDS:
            break
        length = min(end - start, REFERENCE_SECONDS - total)
        if length < 0.8:
            continue
        a, b = int(start * rate), int((start + length) * rate)
        piece = audio[a:b]
        if len(piece):
            pieces.append(piece)
            total += len(piece) / rate
    if total < 3.0:
        return None
    return embed(np.concatenate(pieces), rate)
