# GUIDE -- traduction par NLLB-200 (et modeles africains specialises).
#  - TOKENS        : code Polyglot -> code NLLB (ex. 'wol' -> 'wol_Latn'). Liste des codes : FLORES-200.
#  - AfricanTranslator.available(name) : le modele est-il installe et la RAM suffisante (0,9 Gio) ?
#  - NllbFirst     : essaie NLLB, et repasse a l'ancien traducteur (Argos) en cas d'echec.
#  Modele : models/african/nllb (installer_nllb.py). Licence CC-BY-NC-4.0.
"""Traduction locale expérimentale, sans téléchargement durant la capture.

NLLB : dioula et wolof. Modèle baoulé spécialisé : français ↔ baoulé.
Les autres directions baoulé passent explicitement par le français.
"""
import json
import gc
from pathlib import Path
from types import SimpleNamespace
from languages import AFRICAN_LANGUAGES, NLLB_ROUTED
from resources import detect_resources, GIB

TOKENS = {"en": "eng_Latn", "fr": "fra_Latn", "es": "spa_Latn", "zh": "zho_Hans",
          "dyu": "dyu_Latn", "wol": "wol_Latn", "bci": "bci_Latn",
          "de": "deu_Latn", "it": "ita_Latn", "pt": "por_Latn", "ar": "arb_Arab", "ru": "rus_Cyrl", "nl": "nld_Latn",
          "tr": "tur_Latn", "ja": "jpn_Jpan", "ko": "kor_Hang", "hi": "hin_Deva", "sw": "swh_Latn", "ha": "hau_Latn",
          "yo": "yor_Latn", "ln": "lin_Latn", "am": "amh_Ethi", "so": "som_Latn", "pl": "pol_Latn", "uk": "ukr_Cyrl",
          "vi": "vie_Latn", "id": "ind_Latn", "fa": "pes_Arab", "ig": "ibo_Latn", "bm": "bam_Latn", "ak": "aka_Latn",
          "ee": "ewe_Latn", "mos": "mos_Latn", "ff": "fuv_Latn", "zu": "zul_Latn", "rw": "kin_Latn"}
MODEL_IDS = {"nllb": "facebook/nllb-200-distilled-600M",
             "baoule": "GaindeNdiaye/nllb-baoule-v1"}


def translation_route(source, target):
    """Détermine les étapes Argos et NLLB, avec pivot français lorsque nécessaire pour le baoulé."""
    if source == target:
        return []
    if source == "bci":
        return [("baoule", "bci", "fr")] + ([] if target == "fr" else translation_route("fr", target))
    if target == "bci":
        return ([] if source == "fr" else translation_route(source, "fr")) + [("baoule", "fr", "bci")]
    return [("nllb" if source in NLLB_ROUTED or target in NLLB_ROUTED else "argos", source, target)]


class AfricanTranslator:
    def __init__(self, root):
        self.root = Path(root)
        self.loaded_name = None
        self.translator = None
        self.tokenizer = None

    def available(self, name):
        """Le modele est-il installe ? (sans le charger)"""
        folder = self.root / name
        return all((folder / filename).is_file() for filename in ("model.bin", "config.json", "tokenizer.json", "polyglot-model.json"))

    def require_pair(self, source, target):
        """Vérifie les modèles africains requis par une route avant d’accepter la session."""
        for name, _, _ in translation_route("fr" if source == "auto" else source, target):
            if name == "argos":
                continue
            folder = self.root / name
            if not all((folder / filename).is_file() for filename in ("model.bin", "config.json", "tokenizer.json", "polyglot-model.json")):
                raise ValueError("Modèle de traduction africaine absent. Lancez INSTALLER_LANGUES_AFRICAINES.cmd, choisissez la langue, puis redémarrez le moteur.")
            info = json.loads((folder / "polyglot-model.json").read_text(encoding="utf-8"))
            if info.get("model") != MODEL_IDS[name] or info.get("format") != 1:
                raise ValueError("Modèle africain incompatible : relancez son installation.")

    def load(self, name):
        """Charge un modèle africain CTranslate2 local après le contrôle de mémoire disponible."""
        if self.loaded_name == name:
            return
        # Un seul modèle en mémoire, même pour une traduction via deux modèles.
        self.translator = self.tokenizer = None
        self.loaded_name = None
        gc.collect()
        resources = detect_resources()
        if resources.available is not None and resources.available < 0.9 * GIB:  # NLLB 600M int8 : environ 0,7 Gio
            raise ValueError("Mémoire insuffisante pour ce modèle de langue. Fermez des applications puis relancez la traduction.")
        import ctranslate2
        from tokenizers import Tokenizer
        folder = self.root / name
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.translator = ctranslate2.Translator(str(folder), device="cpu", compute_type="int8",
            inter_threads=1, intra_threads=max(1, min(4, resources.cpus - 1)))
        self.loaded_name = name

    def direct(self, text, name, source, target):
        """Tokenise un passage, traduit avec le modèle africain indiqué et décode sa sortie dans la langue cible."""
        self.load(name)
        for code in (source, target):
            if self.tokenizer.token_to_id(TOKENS[code]) is None:
                raise ValueError(f"Token de langue {code} absent du modèle installé")
        tokens = self.tokenizer.encode(text, add_special_tokens=False).tokens
        if not tokens:
            return ""
        # Pas de troncature silencieuse : traiter chaque portion de texte.
        values = []
        for start in range(0, len(tokens), 192):
            chunk = [TOKENS[source]] + tokens[start:start + 192] + ["</s>"]
            result = self.translator.translate_batch([chunk], target_prefix=[[TOKENS[target]]],
                beam_size=2, max_decoding_length=512)[0].hypotheses[0]
            if len(result) >= 512:
                raise ValueError("Traduction trop longue : utilisez des sous-titres plus courts")
            if result and result[0] == TOKENS[target]:
                result = result[1:]
            ids = [self.tokenizer.token_to_id(token) for token in result]
            if any(token is None for token in ids):
                raise ValueError("Réponse incompatible avec le vocabulaire du modèle")
            values.append(self.tokenizer.decode(ids, skip_special_tokens=True).strip())
        value = ("" if target in ("zh", "ja") else " ").join(values).strip()
        if not value:
            raise ValueError("Le modèle africain n’a pas produit de traduction")
        return value

    def translate(self, text, source, target, classic):
        """Exécute la route de traduction africaine complète, avec le traducteur classique fourni pour les étapes Argos."""
        self.require_pair(source, target)
        for name, a, b in translation_route(source, target):
            text = classic(text, a, b) if name == "argos" else self.direct(text, name, a, b)
        return text


class NllbFirst:
    """Phrases finales des paires frequentes : NLLB-200, et l'ancien moteur en secours."""
    def __init__(self, manager, source, target, fallback):
        self.manager, self.source, self.target, self.fallback = manager, source, target, fallback

    def hypotheses(self, text, num_hypotheses=1):
        if num_hypotheses == 1:
            try:
                return [SimpleNamespace(value=self.manager.direct(text, "nllb", self.source, self.target))]
            except Exception as error:
                print(f"NLLB indisponible ({error}) : moteur classique utilise.", flush=True)
        return self.fallback.hypotheses(text, num_hypotheses=num_hypotheses)


class AfricanTranslation:
    def __init__(self, manager, source, target, classic):
        self.manager, self.source, self.target, self.classic = manager, source, target, classic

    def hypotheses(self, text, num_hypotheses=1):
        if num_hypotheses != 1:
            raise ValueError("Une seule hypothèse pour les langues africaines")
        return [SimpleNamespace(value=self.manager.translate(text, self.source, self.target, self.classic))]
