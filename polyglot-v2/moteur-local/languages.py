# GUIDE -- listes des langues du moteur local.
#  Depuis le 18/12/2026, toutes les langues viennent de la TABLE UNIQUE langues_nllb.py (202 langues de
#  NLLB-200 + le baoule). Pour ajouter une langue : une ligne dans langues_nllb.LANGUES, rien d'autre ici.
#  - AUDIO_LANGUAGES      : langues que Whisper peut ECOUTER quand l'utilisateur les choisit (langue source).
#  - AUTO_DETECT_LANGUAGES: langues acceptees par la DETECTION AUTOMATIQUE (« Automatique ») : on garde les
#                           25 langues d'avant pour que la detection reste fiable avec les petits modeles
#                           Whisper (tiny/base confondent facilement francais/catalan/occitan...).
#  - AFRICAN_LANGUAGES    : dioula, baoule, wolof (sans ecoute Whisper : sous-titres ou Meta MMS).
#  - NLLB_ROUTED          : langues traduites par NLLB-200 (toutes sauf en/fr/es/zh, traduites par Argos).
#  - NLLB_PREFERRED       : paires frequentes ou NLLB remplace Argos pour les phrases finales.
"""Langues exposées et modèles directs nécessaires au réseau de traduction."""
from langues_nllb import LANGUES, WHISPER

# Langues reconnues a l'oral (Whisper). Les 25 d'avant le 18/12/2026 restent la base de la detection auto.
WHISPER_EXTRA = {"de", "it", "pt", "ar", "ru", "nl", "tr", "ja", "ko", "hi", "sw", "ha", "yo", "ln", "am", "so",
                 "pl", "uk", "vi", "id", "fa"}
AUTO_DETECT_LANGUAGES = {"en", "fr", "es", "zh"} | WHISPER_EXTRA
AUDIO_LANGUAGES = AUTO_DETECT_LANGUAGES | WHISPER           # + toutes les langues Whisper presentes dans NLLB-200
# Sans reconnaissance Whisper : sous-titres, texte ou Meta MMS.
AFRICAN_LANGUAGES = {"dyu", "bci", "wol"}
# Langues traduites par NLLB-200 (modele hors ligne, 202 langues) : toutes, sauf les 4 langues d'Argos.
ARGOS_LANGUAGES = {"en", "fr", "es", "zh"}
NLLB_LANGUAGES = {code for code, *_ in LANGUES} - ARGOS_LANGUAGES - AFRICAN_LANGUAGES
NLLB_ROUTED = AFRICAN_LANGUAGES | NLLB_LANGUAGES
# Paires frequentes : NLLB pour les phrases finales (meilleure qualite), Argos pour les brouillons (rapide).
NLLB_PREFERRED = {"en", "fr", "es"}
LANGUAGES = AUDIO_LANGUAGES | NLLB_ROUTED | ARGOS_LANGUAGES
BASE_PAIRS = [("en", "fr"), ("fr", "en"), ("en", "es"), ("es", "en")]
MODEL_PAIRS = BASE_PAIRS + [("en", "zh"), ("zh", "en")]
SAMPLE_TEXTS = {"en": "Hello, welcome.", "fr": "Bonjour, bienvenue.",
                "es": "Hola, bienvenido.", "zh": "你好，欢迎。"}
