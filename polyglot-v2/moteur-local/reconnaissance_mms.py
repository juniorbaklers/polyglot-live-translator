# GUIDE -- reconnaissance de la parole Meta MMS (facebook/mms-1b-all) pour les langues que Whisper ne connait pas :
# dioula, baoule, wolof, igbo, bambara, akan/twi, ewe, moore, peul, zoulou, kinyarwanda, et depuis le 26/12/2026
# 57 autres langues traduites par NLLB-200 (xhosa, tigrigna, kabyle, fon, kikuyu, sango, luganda, cebuano...).
#  - CODES        : code GUELAGLOU -> codes MMS (ISO 639-3) essayes dans l'ordre.
#  - installed()  : modele present dans models/mms-1b-all (installer_mms.py / INSTALLER_MMS.cmd).
#  - MMS          : charge le modele une fois (carte NVIDIA en float16 si possible), change d'« adaptateur »
#                   de langue a la demande (2 Mo chacun) et renvoie des phrases horodatees (debut, fin, texte).
#                   Carte NVIDIA : float16, 14 fois plus vite que le temps reel (mesure RTX 3070 : 1,2 s pour 16,8 s).
#                   Processeur avec 5 Go libres : modele normal (environ 2 fois plus lent que le temps reel).
#                   Petit ordinateur (moins de 5 Go libres) : modele compresse en int8 (0,6 Go au lieu de 4 Go,
#                   meme texte, mais environ 4 fois plus lent que le temps reel ; changer de langue le recharge).
# Le modele ne connait pas la ponctuation ni les majuscules : les phrases sont coupees aux pauses de la voix.
# Licence du modele : CC-BY-NC 4.0 (usage non commercial). Accepte par l'utilisateur le 16/12/2026.
"""Reconnaissance de la parole Meta MMS pour les langues africaines absentes de Whisper."""
import json
import os
import threading
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
MODEL_DIR = ENGINE / "models" / "mms-1b-all"
REPO = "facebook/mms-1b-all"
CODES = {"dyu": ["dyu"], "bci": ["bci"], "wol": ["wol"], "ig": ["ibo"], "bm": ["bam"], "ak": ["aka", "twi", "tw-akuapem", "tw-asante"],
         "ee": ["ewe"], "mos": ["mos"], "ff": ["ful", "fuv", "fuc", "fub", "fuf"], "zu": ["zul"], "rw": ["kin"]}
# 26/12/2026 : 57 langues de plus, ecoutees par MMS ET traduites par NLLB-200 (chaine complete : ecouter, traduire,
# doubler). Codes releves dans models/mms-1b-all/vocab.json (1 198 langues). Les modules de langue (environ 9 Mo
# chacun) sont telecharges par INSTALLER_MMS.cmd ; tant qu'ils ne le sont pas, la langue reste « texte seulement ».
CODES.update({
    "ace-arab": ["ace"], "ace": ["ace"], "ast": ["ast"], "awa": ["awa"], "ay": ["ayr"], "azb": ["azb"],
    "ban": ["ban"], "bem": ["bem"], "ceb": ["ceb"], "ckb": ["ckb"], "crh": ["crh"], "dik": ["dik"],
    "dz": ["dzo"], "eo": ["epo"], "fj": ["fij"], "fon": ["fon"], "om": ["orm"], "ga": ["gle"],
    "gn": ["grn"], "hne": ["hne"], "ilo": ["ilo"], "jv": ["jav"], "kab": ["kab"], "kac": ["kac"],
    "kam": ["kam"], "kbp": ["kbp"], "kea": ["kea"], "ki": ["kik"], "ky": ["kir"], "kmr": ["kmr-script_latin"],
    "lg": ["lug"], "luo": ["luo"], "mag": ["mag"], "mai": ["mai"], "min": ["min"], "nso": ["nso"],
    "nus": ["nus"], "ny": ["nya"], "or": ["ory"], "pag": ["pag"], "pap": ["pap"], "qu": ["quy"],
    "rn": ["run"], "sg": ["sag"], "sat": ["sat"], "shn": ["shn"], "sm": ["smo"], "taq": ["taq"],
    "taq-tfng": ["taq"], "ti": ["tir"], "tpi": ["tpi"], "ts": ["tso"], "ug": ["uig-script_arabic"], "umb": ["umb"],
    "war": ["war"], "xh": ["xho"], "yue": ["yue-script_traditional"],
})
RATE = 16000
FRAME = 0.02                      # une sortie du modele toutes les 20 ms


def info():
    try:
        return json.loads((MODEL_DIR / "polyglot-model.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def installed():
    return (MODEL_DIR / "model.safetensors").is_file() and bool(info().get("adapters"))


def code_for(language):
    """Code MMS installe pour une langue GUELAGLOU (None si absent)."""
    adapters = info().get("adapters", {})
    return adapters.get(language)


def supported():
    return set(info().get("adapters", {}))


def speech_regions(audio, rate=RATE, max_len=18.0):
    """Passages parles (debut, fin) en secondes, trouves par l'energie du son ; morceaux de 18 s au plus."""
    hop = int(rate * 0.03)
    if len(audio) < hop * 4:
        return []
    frames = len(audio) // hop
    rms = np.sqrt(np.mean(audio[:frames * hop].reshape(frames, hop) ** 2, axis=1) + 1e-12)
    threshold = max(0.004, float(np.percentile(rms, 20)) * 2.2, float(np.max(rms)) * 0.03)
    active = rms > threshold
    regions, start, silent = [], None, 0
    for i, on in enumerate(active):
        if on:
            if start is None:
                start = i
            silent = 0
        elif start is not None:
            silent += 1
            if silent * 0.03 >= 0.45:
                regions.append((start, i - silent + 1))
                start, silent = None, 0
    if start is not None:
        regions.append((start, frames))
    out = []
    for a, b in regions:
        a, b = max(0, a - 5), min(frames, b + 5)              # 150 ms de marge
        if (b - a) * 0.03 < 0.3:
            continue
        # morceaux trop longs : coupe au point le plus calme
        while (b - a) * 0.03 > max_len:
            lo, hi = a + int(max_len * 0.5 / 0.03), a + int(max_len / 0.03)
            cut = lo + int(np.argmin(rms[lo:hi]))
            out.append((a * 0.03, cut * 0.03))
            a = cut
        out.append((a * 0.03, b * 0.03))
    return out


def capacite_free():
    try:
        import capacite
        return capacite.ram_libre()
    except Exception:
        return None


class MMS:
    _lock = threading.Lock()
    _instance = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = MMS()
            return cls._instance

    def __init__(self):
        import torch
        if not installed():
            raise RuntimeError("La reconnaissance Meta MMS n'est pas installée. Double-cliquez sur "
                               "moteur-local\\INSTALLER_MMS.cmd (≈ 4 Go, Internet une seule fois).")
        self.torch = torch
        force_cpu = os.environ.get("GLOU_MMS_CPU") == "1"            # essais : simuler un petit ordinateur
        self.device = "cuda" if torch.cuda.is_available() and not force_cpu else "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        free = None
        if self.device == "cpu":
            try:
                import capacite
                free = capacite.ram_libre()
                if free is not None and free < 2.5 * 1024 ** 3:
                    raise RuntimeError(f"Mémoire libre insuffisante pour la reconnaissance Meta MMS ({free / 1024 ** 3:.1f} Go libres, "
                                       "2,5 Go nécessaires pendant le chargement). Fermez les programmes inutilisés "
                                       "(navigateur, QGIS…) puis relancez, ou activez la reconnaissance en ligne.")
            except ImportError:
                pass
            torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))
        # int8 seulement quand la memoire manque : plus lent sur le processeur, mais tient dans 0,6 Go
        self.compressed = self.device == "cpu" and (os.environ.get("GLOU_MMS_INT8") == "1" or
                                                    (free is not None and free < 5 * 1024 ** 3))
        self.run_lock = threading.Lock()
        self.current = None
        first = next(iter(info()["adapters"].values()))
        try:
            self._load(first)
        except Exception as error:
            if self.device != "cuda":
                raise
            # petite carte graphique (moins de 3 Go libres) : on passe sur le processeur
            self.model = None
            torch.cuda.empty_cache()
            self.device, self.dtype = "cpu", torch.float32
            self.compressed = (capacite_free() or 0) < 5 * 1024 ** 3
            self.error = str(error)
            self._load(first)

    def _load(self, code):
        from transformers import AutoProcessor, Wav2Vec2ForCTC
        self.model = None
        self.processor = AutoProcessor.from_pretrained(str(MODEL_DIR), target_lang=code)
        model = Wav2Vec2ForCTC.from_pretrained(str(MODEL_DIR), target_lang=code, ignore_mismatched_sizes=True,
                                               torch_dtype=self.dtype).eval()
        if self.compressed:
            # int8 sur le processeur : memoire divisee par 3, calcul plus rapide, precision presque identique
            try:
                model = self.torch.ao.quantization.quantize_dynamic(model, {self.torch.nn.Linear}, dtype=self.torch.qint8)
            except Exception:
                pass                                            # version de torch sans int8 : modele normal
        self.model = model.to(self.device)
        self.current = code

    def use(self, code):
        if code == self.current:
            return
        if self.compressed:
            self._load(code)
        else:
            self.processor.tokenizer.set_target_lang(code)
            self.model.load_adapter(code)
            self.model.to(self.device, dtype=self.dtype)
            self.current = code

    def _words(self, audio):
        torch = self.torch
        inputs = self.processor(audio, sampling_rate=RATE, return_tensors="pt")
        values = inputs["input_values"].to(self.device, dtype=self.dtype)
        with torch.inference_mode():
            logits = self.model(values).logits[0].float()
        ids = torch.argmax(logits, dim=-1).cpu().numpy()
        decoded = self.processor.tokenizer.decode(ids, output_word_offsets=True)
        ratio = getattr(self.model.config, "inputs_to_logits_ratio", 320) / RATE
        return [(w["start_offset"] * ratio, w["end_offset"] * ratio + ratio, w["word"]) for w in decoded.word_offsets]

    def transcribe(self, audio, language, max_words=14, pause=0.6):
        """audio : float32 mono 16 kHz. Renvoie [(debut, fin, texte)] relatifs au debut de l'audio."""
        code = code_for(language)
        if code is None:
            raise RuntimeError(f"La langue « {language} » n'est pas installée dans Meta MMS.")
        audio = np.asarray(audio, dtype=np.float32)
        sentences = []
        with self.run_lock:
            self.use(code)
            for a, b in speech_regions(audio):
                piece = audio[int(a * RATE):int(b * RATE)]
                words = [(a + s, a + e, w) for s, e, w in self._words(piece) if w.strip()]
                current = []
                for word in words:
                    if current and (word[0] - current[-1][1] > pause or len(current) >= max_words):
                        sentences.append(current)
                        current = []
                    current.append(word)
                if current:
                    sentences.append(current)
        out = []
        for words in sentences:
            text = " ".join(w for _, _, w in words).strip()
            if text:
                text = text[0].upper() + text[1:]
                out.append((round(float(words[0][0]), 3), round(float(words[-1][1]), 3), text))
        return out
