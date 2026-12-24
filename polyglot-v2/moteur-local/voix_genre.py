# GUIDE -- choix d'une voix d'HOMME ou de FEMME pour le doublage et la lecture a voix haute (Phase 1, 18/12/2026).
#  - Le choix est commun a tout GUELAGLOU : il est garde dans glou_voix.json (a la racine du dossier).
#    GUELAGLOU Video (doublage enregistre et voix en direct) et l'extension (lecture a voix haute) le lisent.
#  - KOKORO : voix Kokoro-82M choisies pour chaque langue et chaque genre. Changer une voix = changer son nom ici
#    (liste complete dans models/kokoro/voices-v1.0.bin, ex. am_michael = homme americain).
#    Le francais n'a qu'une voix de FEMME dans Kokoro (ff_siwis) : la voix d'homme francaise vient de Piper.
#  - PIPER : la voix installee par defaut s'appelle models/voices/<langue>.onnx. Une voix de l'autre genre,
#    installee par INSTALLER_VOIX_HOMME_FEMME.cmd, s'appelle <langue>-homme.onnx ou <langue>-femme.onnx,
#    avec un petit fichier <langue>-homme.voix.json qui dit quel locuteur prendre (voix a plusieurs locuteurs).
#  - Si la voix du genre choisi n'existe pas pour une langue, l'autre voix est utilisee et describe() le dit.
"""Voix d'homme ou de femme : reglage commun et choix de la voix pour chaque langue."""
import json
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
PREF = ROOT / "glou_voix.json"
PIPER_DIR = ENGINE / "models" / "voices"

GENRES = {"femme": "Voix de femme", "homme": "Voix d'homme"}
DEFAUT = "femme"            # comportement d'avant la Phase 1 (toutes les voix Kokoro etaient des voix de femme)

# Langue GUELAGLOU -> (langue espeak pour Kokoro, {genre: voix Kokoro}).
# Une langue sans voix « homme » ici (francais) prend Piper <langue>-homme.onnx si elle est installee.
KOKORO = {
    "en": ("en-us", {"femme": "af_heart", "homme": "am_michael"}),
    "fr": ("fr-fr", {"femme": "ff_siwis"}),
    "es": ("es", {"femme": "ef_dora", "homme": "em_alex"}),
    "it": ("it", {"femme": "if_sara", "homme": "im_nicola"}),
    "pt": ("pt-br", {"femme": "pf_dora", "homme": "pm_alex"}),
    "hi": ("hi", {"femme": "hf_alpha", "homme": "hm_omega"}),
    "zh": ("cmn", {"femme": "zf_xiaobei", "homme": "zm_yunxi"}),
}

# Genre des voix Piper installees par defaut (nom du jeu de donnees -> genre), pour savoir si la voix
# <langue>.onnx convient deja au genre demande. Inconnu = la voix est utilisee pour les deux genres.
GENRE_PIPER_DEFAUT = {"siwis": "femme", "lessac": "femme", "kerstin": "femme", "clartts": "femme", "paola": "femme",
                      "kss": "femme", "lada": "femme", "vais1000": "femme", "huayan": "femme", "amir": "homme",
                      "pratham": "homme", "darkman": "homme", "cadu": "homme", "denis": "homme", "dfki": "homme"}


def genre():
    """Genre choisi par l'utilisateur (« femme » si rien n'est encore choisi)."""
    try:
        value = json.loads(PREF.read_text(encoding="utf-8")).get("genre")
        return value if value in GENRES else DEFAUT
    except (OSError, ValueError, AttributeError):
        return DEFAUT


def set_genre(value):
    """Enregistre le genre (ecriture atomique : un fichier a moitie ecrit ne casse pas le reglage)."""
    if value not in GENRES:
        raise ValueError(f"Genre de voix inconnu : {value}")
    tmp = PREF.with_suffix(".tmp")
    tmp.write_text(json.dumps({"genre": value}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(PREF)


# Phase 3 (24/12/2026) : AUTRES voix Kokoro du meme genre, pour que deux personnes du meme genre n'aient pas la
# meme voix au doublage (Personne 1 = voix de KOKORO, Personne 3 du meme genre = 1re voix ci-dessous, etc.).
# Toutes ces voix sont dans models/kokoro/voices-v1.0.bin (Kokoro-82M, Apache-2.0). Langue absente ici : la meme
# voix est reprise pour toutes les personnes du meme genre.
KOKORO_AUTRES = {
    "en": {"femme": ["af_bella", "af_nicole", "bf_emma"], "homme": ["am_adam", "bm_george", "am_fenrir"]},
    "es": {"homme": ["em_santa"]},
    "pt": {"homme": ["pm_santa"]},
    "hi": {"femme": ["hf_beta"], "homme": ["hm_psi"]},
    "zh": {"femme": ["zf_xiaoni", "zf_xiaoxiao", "zf_xiaoyi"], "homme": ["zm_yunjian", "zm_yunxia", "zm_yunyang"]},
}


def kokoro_voice(language, wanted=None, variant=0):
    """(langue espeak, voix Kokoro, genre obtenu) ou None si Kokoro ne lit pas cette langue.
    variant (Phase 3) : 0 = voix habituelle, 1, 2... = autres voix du meme genre (KOKORO_AUTRES), en boucle."""
    if language not in KOKORO:
        return None
    wanted = wanted or genre()
    lang, voices = KOKORO[language]
    if wanted in voices:
        choices = [voices[wanted]] + KOKORO_AUTRES.get(language, {}).get(wanted, [])
        return lang, choices[variant % len(choices)], wanted
    other = next(iter(voices))
    return lang, voices[other], other


def _ok(model):
    return model.is_file() and model.with_suffix(".onnx.json").is_file()


def _default_genre(language):
    """Genre de la voix Piper par defaut <langue>.onnx (None si inconnu)."""
    try:
        config = json.loads((PIPER_DIR / f"{language}.onnx.json").read_text(encoding="utf-8"))
        return GENRE_PIPER_DEFAUT.get(str(config.get("dataset", "")).lower())
    except (OSError, ValueError):
        return None


def piper_voice(language, wanted=None):
    """Voix Piper a utiliser : (chemin du modele, numero du locuteur ou None, genre obtenu ou None), ou None."""
    wanted = wanted or genre()
    special = PIPER_DIR / f"{language}-{wanted}.onnx"
    if _ok(special):
        speaker = None
        try:
            info = json.loads(special.with_suffix(".voix.json").read_text(encoding="utf-8"))
            speaker = info.get("locuteur_id")
        except (OSError, ValueError):
            pass
        return special, speaker, wanted
    default = PIPER_DIR / f"{language}.onnx"
    if _ok(default):
        return default, None, _default_genre(language)
    other = PIPER_DIR / f"{language}-{'femme' if wanted == 'homme' else 'homme'}.onnx"
    if _ok(other):
        return piper_voice(language, "femme" if wanted == "homme" else "homme")
    return None


def has_piper_genre(language, wanted=None):
    """Vrai si une voix Piper du genre demande est installee pour cette langue."""
    found = piper_voice(language, wanted)
    return bool(found) and found[2] in (None, wanted or genre())


def note(obtained, wanted=None):
    """Petit texte ajoute a la description quand le genre demande n'existe pas pour la langue."""
    wanted = wanted or genre()
    if obtained is None or obtained == wanted:
        return ""
    return f" — pas de {GENRES[wanted].lower()} pour cette langue : {GENRES[obtained].lower()} utilisée"
