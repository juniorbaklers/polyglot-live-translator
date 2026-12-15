# GUIDE -- listes des langues. AUDIO_LANGUAGES = langues que Whisper peut ecouter ;
# NLLB_ROUTED = langues traduites par NLLB-200 ; NLLB_PREFERRED = langues ou NLLB remplace Argos
# pour les phrases finales. Ajouter un code ici ET dans african_translation.TOKENS ET dans les listes
# deroulantes (extension/popup.html, video-locale/polyglot_video.py : TARGETS / SOURCES / LANG_NAMES).
"""Langues exposées et modèles directs nécessaires au réseau de traduction."""
# Langues reconnues a l'oral (Whisper) : les 4 d'origine + celles ajoutees avec NLLB-200.
WHISPER_EXTRA = {"de", "it", "pt", "ar", "ru", "nl", "tr", "ja", "ko", "hi", "sw", "ha", "yo", "ln", "am", "so",
                 "pl", "uk", "vi", "id", "fa"}
AUDIO_LANGUAGES = {"en", "fr", "es", "zh"} | WHISPER_EXTRA
# Sans reconnaissance audio : sous-titres ou texte uniquement.
AFRICAN_LANGUAGES = {"dyu", "bci", "wol"}
# Langues traduites par NLLB-200 (modele hors ligne, 200 langues).
NLLB_LANGUAGES = WHISPER_EXTRA | {"ig", "bm", "ak", "ee", "mos", "ff", "zu", "rw"}
NLLB_ROUTED = AFRICAN_LANGUAGES | NLLB_LANGUAGES
# Paires frequentes : NLLB pour les phrases finales (meilleure qualite), Argos pour les brouillons (rapide).
NLLB_PREFERRED = {"en", "fr", "es"}
LANGUAGES = AUDIO_LANGUAGES | NLLB_ROUTED
BASE_PAIRS = [("en", "fr"), ("fr", "en"), ("en", "es"), ("es", "en")]
MODEL_PAIRS = BASE_PAIRS + [("en", "zh"), ("zh", "en")]
SAMPLE_TEXTS = {"en": "Hello, welcome.", "fr": "Bonjour, bienvenue.",
                "es": "Hola, bienvenido.", "zh": "你好，欢迎。"}
