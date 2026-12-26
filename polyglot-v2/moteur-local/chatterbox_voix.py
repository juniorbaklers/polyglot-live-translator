# GUIDE -- Phase 4 bis (26/12/2026) : voix d'origine avec CHATTERBOX MULTILINGUAL (Resemble AI, licence MIT), en option.
#  Plus naturel qu'OpenVoice : Chatterbox fabrique directement la phrase traduite avec la voix de la personne (il
#  ecoute un echantillon de 10 a 15 s de sa voix). Seulement avec une carte NVIDIA, et pour 22 langues (CHATTERBOX_LANGS ;
#  le japonais est exclu car son paquet de prononciation, pykakasi, est sous licence GPL). Ailleurs, OpenVoice reste utilise.
#  Organisation :
#   - Chatterbox exige torch 2.6, transformers 5.2 et numpy < 2 : il vit dans son PROPRE environnement Python
#     (moteur-local\.venv-chatterbox) pour ne rien casser du moteur. GUELAGLOU le lance comme programme separe
#     (chatterbox_travail.py) avec la liste des phrases a dire ; le programme rend un fichier WAV par phrase.
#   - Modele telecharge dans moteur-local\models\chatterbox (HF_HOME), environ 3 Go avec torch a part.
#  Installation : moteur-local\INSTALLER_CHATTERBOX.cmd (installer_chatterbox.py).
#  Fonctions :
#   - installed() / cuda()         : environnement et modele installes ? carte NVIDIA vue par l'installateur ?
#   - usable(language)             : Chatterbox utilisable pour cette langue sur ce PC (installe + NVIDIA + langue).
#   - synthesize(phrases, dossier, progress, cancel) : fait dire toutes les phrases d'un coup (le modele n'est charge
#                                    qu'une fois). phrases = [{"texte", "langue", "reference" (WAV), "duree_max"}].
#                                    Renvoie une liste de (echantillons float32, frequence) dans le meme ordre.
#  Chaque son produit par Chatterbox porte le filigrane inaudible PerTh de Resemble AI (MIT).
"""Voix d'origine avec Chatterbox Multilingual, dans un environnement Python separe."""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
VENV = ENGINE / ".venv-chatterbox"
PYTHON = VENV / "Scripts" / ("pythonw.exe" if sys.platform == "win32" else "python")
MODELS = ENGINE / "models" / "chatterbox"
INFO = MODELS / "polyglot-model.json"
WORKER = ENGINE / "chatterbox_travail.py"
LOG = ENGINE.parent / "polyglot-chatterbox.log"
# Langues de Chatterbox Multilingual (codes identiques a ceux de GUELAGLOU), sans le japonais (pykakasi = GPL).
CHATTERBOX_LANGS = {"ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "it", "ko", "ms", "nl", "no", "pl",
                    "pt", "ru", "sv", "sw", "tr", "zh"}


def _info():
    try:
        return json.loads(INFO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def installed():
    return PYTHON.is_file() and WORKER.is_file() and _info().get("format") == 1


def cuda():
    return bool(_info().get("cuda"))


def usable(language):
    return language in CHATTERBOX_LANGS and installed() and cuda()


def _read_wav(path):
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if handle.getnchannels() == 2:
            pcm = pcm.reshape(-1, 2).mean(axis=1)
    return pcm, rate


def synthesize(phrases, folder, progress=None, cancel=None):
    """Toutes les phrases d'un coup dans le programme separe. Leve RuntimeError avec la fin du journal en cas d'echec."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    job = {"phrases": []}
    for index, phrase in enumerate(phrases):
        job["phrases"].append(dict(phrase, sortie=str(folder / f"phrase_{index:05d}.wav")))
    job_path = folder / "travail.json"
    job_path.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    process = subprocess.Popen([str(PYTHON), str(WORKER), str(job_path)], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                               cwd=str(ENGINE), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = []
    for line in process.stdout:
        if cancel is not None and cancel.is_set():
            process.kill()
            raise InterruptedError("Export annule")
        if line.startswith("AVANCEMENT ") and progress:
            try:
                progress(float(line.split()[1]))
            except ValueError:
                pass
        elif line.strip():
            lines.append(line.rstrip())
    process.wait()
    if process.returncode != 0:
        raise RuntimeError("Chatterbox a échoué :\n" + "\n".join(lines[-15:]))
    results = []
    for phrase in job["phrases"]:
        path = Path(phrase["sortie"])
        results.append(_read_wav(path) if path.is_file() else (np.zeros(0, np.float32), 24000))
        path.unlink(missing_ok=True)
    return results
