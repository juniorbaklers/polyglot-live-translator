# GUIDE -- apprendre des doublages proposes par un site (YouTube...) pour une video lue a partir d'un lien.
#  - DubListener : en arriere-plan, ecoute la piste son DOUBLEE dans la langue cible (recue comme la lecture en ligne,
#    dans le dossier temporaire efface a la fermeture) et la transcrit avec Whisper, 30 s par 30 s, sans gener la
#    lecture (pause entre deux passages ; desactive sur les petits ordinateurs).
#  - pairs(items, cues, ...) : rapproche chaque phrase reconnue de ce que dit le doublage AU MEME MOMENT et ne garde
#    que les paires sures : texte assez long, longueur proche de la traduction GUELAGLOU, et des mots en commun avec
#    elle (sinon le doublage dit autre chose a cet instant : rien n'est appris).
#  - Doublage marque « automatique » par le site : affiche pour comparaison, jamais appris.
"""Apprentissage a partir des doublages proposes par les sites."""
import re
import threading
import time
import traceback

WINDOW = 30.0
STOP = {"le", "la", "les", "un", "une", "des", "de", "du", "et", "a", "à", "en", "que", "qui", "il", "elle", "je", "tu",
        "nous", "vous", "ils", "ce", "c", "l", "d", "est", "the", "a", "an", "of", "to", "and", "is", "in", "it", "you", "el",
        "los", "las", "y", "que", "en", "de"}


def words(text):
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 2 and w not in STOP}


_BEST = {}


def best_model(fallback):
    """Pour ecouter un doublage (en arriere-plan, sans urgence) : le meilleur Whisper deja installe sur la carte
    NVIDIA (large-v3-turbo de GUELAGLOU Direct, sinon small) ; a defaut, celui du lecteur."""
    if "model" in _BEST:
        return _BEST["model"]
    try:
        import gpu
        if gpu.cuda_available():
            for name in ("large-v3-turbo", "small"):
                if gpu.installed(name):
                    model, device = gpu.load_whisper(name)
                    if device == "carte NVIDIA":
                        _BEST["model"] = (model, name)
                        return _BEST["model"]
    except Exception:
        pass
    return fallback


class DubListener(threading.Thread):
    """Transcrit la piste doublee ; envoie les morceaux reconnus a l'application (events.put(("dub", cues)))."""

    def __init__(self, link, track, language, duration, model_name, beam, events, token, log, tools):
        """tools : (load_tools, open_media, read_audio) du lecteur (memes modeles deja charges)."""
        super().__init__(daemon=True)
        self.tools = tools
        self.link, self.track, self.language, self.duration = link, track, language, duration
        self.model_name, self.beam = model_name, beam
        self.events, self.token, self.log = events, token, log
        self.stopped = False

    def run(self):
        try:
            load_tools, open_media, read_audio = self.tools
            player_model, _used, _engine = load_tools(self.model_name, 1)
            model, name = best_model((player_model, self.model_name))
            self.log(f"Doublage du site : ecoute avec Whisper {name}")
            container = open_media(self.link, "audio", self.track)
            start = 0.0
            while start < self.duration and not self.stopped:
                end = min(self.duration, start + WINDOW)
                audio = read_audio(container, container.streams.audio[0], start, end, 16000, "mono", "flt")
                segments, _info = model.transcribe(audio, language=self.language, beam_size=1, vad_filter=True,
                                                   condition_on_previous_text=False)
                # confiance de Whisper gardee : un passage mal entendu ne sera pas appris
                cues = [{"start": start + s.start, "end": start + s.end, "text": s.text.strip(),
                         "confiance": float(getattr(s, "avg_logprob", 0.0) or 0.0)}
                        for s in segments if s.text.strip()]
                if cues:
                    self.events.put(("dub", cues, self.token))
                start = end
                time.sleep(1.0)                      # laisse la priorite a la traduction de la lecture
        except InterruptedError:
            self.log("Doublage du site : ecoute arretee")
        except Exception:
            self.log("Doublage du site : " + traceback.format_exc())


def pairs(items, cues, assign):
    """[(item, texte du doublage, sur ?)] ; sur = paire assez fiable pour etre apprise."""
    out = []
    for item, group in zip(items, assign(items, cues)):
        if not group:
            continue
        text = " ".join(cues[i]["text"] for i in group).strip()
        mine = item.get("traduction_glou") or item.get("translation") or ""
        if not text or not mine:
            out.append((item, text, False))
            continue
        ratio = len(text) / max(1, len(mine))
        common = words(text) & words(mine)
        share = len(common) / max(1, min(len(words(text)), len(words(mine))))
        confident = min((cues[i].get("confiance", 0.0) for i in group), default=-9) > -0.35
        # noms propres de la phrase (majuscule hors debut) : ils doivent se retrouver tels quels dans le doublage
        names = [w for k, w in enumerate(re.findall(r"[\w'-]+", item.get("original", ""))) if k and w[:1].isupper()
                 and w not in ("I", "I'm", "I've", "I'll", "OK", "Ok")]
        names_ok = all(n.lower() in text.lower() for n in names)
        sure = len(text) >= 12 and 0.5 <= ratio <= 2.0 and share >= 0.35 and confident and names_ok
        out.append((item, text, sure))
    return out
