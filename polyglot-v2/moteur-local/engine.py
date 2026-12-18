# GUIDE (pour modifier) -- coeur du moteur : reconnaissance (Whisper) + traduction.
#  - process()            : traite une fenetre de son envoyee par l'extension ; filtres anti-repetition
#                           (anti_repetition.py) et relance sans VAD pour le chant.
#  - prepare_recognition() / recognize() : choisit Whisper local ou la reconnaissance en ligne (cloud_ai),
#                           avec retour automatique a Whisper si le service en ligne echoue.
#  - translate_text()     : choisit le traducteur. Phrases finales en/fr/es -> NLLB-200 (NllbFirst),
#                           brouillons -> Argos (rapide). IA en ligne -> CloudExpert si activee.
#  - Pour ajouter une langue : une ligne dans langues_nllb.py (table unique des 202 langues NLLB-200).
"""Moteur local réel : aucun service cloud, aucune clé API, aucun texte simulé."""
import io
import os
import re
import time
import uuid
from collections import OrderedDict
from contextual_translation import contextual_translation
from translation_checks import translation_issues
from languages import LANGUAGES, AUDIO_LANGUAGES, AUTO_DETECT_LANGUAGES, AFRICAN_LANGUAGES, BASE_PAIRS, NLLB_ROUTED, NLLB_PREFERRED
from african_translation import AfricanTranslator, AfricanTranslation, NllbFirst
from preferences import DOMAINS, normalized, validate_preferences
from terminology import matching_terms, translate_with_terms
from ai_experts import LocalExpert
from pathlib import Path
from resources import detect_resources, choose_profile, load_model
from anti_repetition import collapse_repetitions, loudness, noise_text, suspicious_segment

os.environ["ARGOS_MODEL_PROVIDER"] = "OPENNMT"
os.environ["ARGOS_DEVICE_TYPE"] = "cpu"
os.environ["ARGOS_CHUNK_TYPE"] = "STANZA"

ROOT = Path(__file__).resolve().parent


def recognition_tokens(text):
    # Les caractères han ne sont pas séparés par des espaces. Ce découpage
    # sert à comparer les préfixes reconnus et signaler les mots incertains.
    """Découpe le texte en unités comparables, y compris les caractères chinois, pour suivre les révisions audio."""
    return re.findall(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+", text.casefold())


def translation_input(text, language, domain):
    # Le domaine est choisi par l'utilisateur. Expliciter ce sens uniquement
    # dans ce domaine, sans changer la transcription affichée ni inventer des mots mal entendus.
    """Précise le sens de certains mots dans le domaine choisi avant traduction, sans modifier la transcription affichée."""
    if language == "en" and domain == "sondages":
        return re.sub(r"(?<!political )\bpart(y|ies)\b",
                      lambda match: "political parties" if match.group(1).lower() == "ies" else "political party",
                      text, flags=re.IGNORECASE)
    return text


def stable_passage_boundary(prefix, previous, following, language):
    """Frontière courte et prudente, pas un analyseur sémantique.

    Une virgule/point-virgule doit se répéter dans deux reconnaissances,
    avec assez de mots avant et après. Les introductions subordonnées et
    les énumérations numériques restent dans la fenêtre de reconnaissance.
    """
    if language not in {'en', 'fr', 'es'}:
        return False
    tokens = recognition_tokens(prefix)
    if not 6 <= len(tokens) <= 24 or len(recognition_tokens(following)) < 3:
        return False
    if not re.search(r'[,;](?:["”»])?$', prefix):
        return False
    normalized_prefix = ' '.join(prefix.casefold().split())
    normalized_previous = ' '.join(previous.casefold().split())
    if not normalized_previous.startswith(normalized_prefix):
        return False
    # Ne pas détacher « si/quand/bien que… » de sa proposition principale.
    dependent = r'^(?:if|when|once|although|unless|because|while|after|before|as soon as|si|quand|lorsque|une fois|bien que|parce que|pour que|avant|après|cuando|aunque|porque|mientras|después|antes)\b'
    if re.match(dependent, normalized_prefix):
        return False
    dangling = {'and', 'or', 'but', 'the', 'a', 'an', 'to', 'of', 'with',
                'et', 'ou', 'mais', 'le', 'la', 'les', 'un', 'une', 'de', 'du', 'des', 'à', 'avec',
                'y', 'o', 'pero', 'el', 'los', 'las', 'una', 'del', 'con', 'para'}
    return tokens[-1] not in dangling and not tokens[-1].isdigit()


class LocalSentenceSplitter:
    """Découpe les courts extraits audio sans modèle ni accès réseau.

    Argos 1.11 utilise ce contrat pour la segmentation, puis conserve ses
    modèles neuronaux locaux pour la traduction proprement dite.
    """

    def __init__(self, pkg):
        self.pkg = pkg

    def split_sentences(self, text):
        return [part.strip() for part in re.split(r'(?<=[。！？])\s*|(?<=[.!?])\s+', text) if part.strip()]


def configure_local_translation(module):
    # Stanza rafraîchit resources.json à chaque nouveau processus, même si
    # ses modèles ont été préchargés. Les courts extraits audio ne
    # nécessitent pas ce détecteur : remplacer le point d'extension Argos
    # avant de construire les traductions évite ce téléchargement implicite.
    """Configure le découpage local Argos pour éviter un téléchargement implicite de Stanza."""
    module.settings.chunk_type = module.settings.ChunkType.STANZA
    module.StanzaSentencizer = LocalSentenceSplitter


class LocalEngine:
    def __init__(self):
        # Le traducteur léger est le chemin normal. L'ancien adaptateur Argos
        # complet reste explicite pour les installations qui le souhaitent.
        # Aucun poids Whisper n'est chargé tant qu'une session audio ne commence.
        self.model = None
        self.audio_decoder = None
        self.precision = False
        self.beam_size = 1
        self.context_limit = 160
        if os.environ.get("POLYGLOT_TRANSLATION_BACKEND", "light") == "light":
            import local_translate
            self.translate_module = local_translate
            print("Traducteur léger : modèles Argos exécutés directement, sans Stanza, spaCy ni PyTorch.", flush=True)
        else:
            import argostranslate.translate
            self.translate_module = argostranslate.translate
            configure_local_translation(self.translate_module)
        vocabulary = ROOT / "VOCABULAIRE.txt"
        self.vocabulary = vocabulary.read_text(encoding="utf-8-sig").strip()[:600] if vocabulary.exists() else ""
        self.african = AfricanTranslator(ROOT / "models" / "african")
        self.configure_session({})
        self.reset_session()
        self.languages = {item.code: item for item in self.translate_module.get_installed_languages()}
        # Une langue absente ne doit pas empêcher le serveur de répondre au
        # diagnostic ni bloquer les autres paires. require_languages vérifie
        # précisément la paire demandée au début de chaque session.

    def ensure_audio_ready(self):
        """Charge Whisper une seule fois, à la première demande audio.

        Appelé dans le travailleur ordonné du serveur, hors de sa boucle réseau.
        Les pages et pistes de sous-titres n'ont pas besoin de ce modèle.
        """
        if self.model is not None:
            return
        from faster_whisper import WhisperModel
        from faster_whisper.audio import decode_audio
        resources = detect_resources()
        requested = choose_profile(resources, os.environ.get("POLYGLOT_MODE", "auto"))
        model, profile = load_model(WhisperModel, ROOT / "models", requested)
        self.audio_decoder = decode_audio
        self.model = model
        self.precision = profile.model == "small"
        self.beam_size = profile.beam
        self.context_limit = profile.context
        memory = "inconnue" if resources.available is None else f"{resources.available / (1024 ** 3):.1f} Gio"
        print(f"Profil audio : {profile.model}, {profile.threads} threads ; RAM disponible {memory}.", flush=True)

    def prepare_recognition(self):
        """Reconnaissance en ligne si elle est configuree et fonctionne, sinon Whisper local."""
        if getattr(self, "cloud_speech", None) is None and not getattr(self, "cloud_speech_failed", False):
            try:
                import cloud_ai
                if cloud_ai.speech_enabled():
                    from faster_whisper.audio import decode_audio
                    self.audio_decoder = decode_audio
                    self.cloud_speech = cloud_ai.CloudSpeech()
                    print("Reconnaissance vocale en ligne : " + cloud_ai.describe(), flush=True)
                    return
            except Exception as error:
                print(f"Reconnaissance en ligne ignorée : {error}", flush=True)
        if getattr(self, "cloud_speech", None) is None:
            self.ensure_audio_ready()

    def recognize(self, window, options):
        """Lance la reconnaissance ; en cas d'echec du service en ligne, bascule sur Whisper local."""
        speech = getattr(self, "cloud_speech", None)
        if speech is not None:
            try:
                segments, info = speech.transcribe(window, language=options["language"],
                                                   initial_prompt=getattr(self, "vocabulary", "") or None)
                return list(segments), info
            except Exception as error:
                self.cloud_speech, self.cloud_speech_failed = None, True
                self.notices.append(f"Reconnaissance en ligne indisponible ({error}). Retour au modèle local.")
                print(f"Reconnaissance en ligne indisponible : {error}", flush=True)
                self.ensure_audio_ready()
        segments, info = self.model.transcribe(window, **options)
        return list(segments), info

    def learned_vocabulary(self, language):
        """Mots appris par GUELAGLOU (noms propres, mots rares des videos) pour aider la reconnaissance ; garde 5 min."""
        if not language:
            return ""
        cache = getattr(self, "_learned_words", {})
        entry = cache.get(language)
        if entry and time.monotonic() - entry[0] < 300:
            return entry[1]
        try:
            import apprentissage
            words = " ".join(apprentissage.memoire().mots_cles(language, 30))
        except Exception:
            words = ""
        cache[language] = (time.monotonic(), words)
        self._learned_words = cache
        return words

    def configure_session(self, options):
        """Valide les préférences puis initialise vocabulaire, corrections, glossaire, expert et contexte de cette session."""
        preferences = validate_preferences(options)
        self.session_vocabulary = ", ".join(filter(None, (DOMAINS[preferences["domain"]], preferences["glossary"])))
        self.corrections = preferences["corrections"]
        self.translate_drafts = options.get("translateDrafts", True)
        self.recognition_quality = preferences["recognitionQuality"]
        self.session_domain = preferences["domain"]
        self.terminology = preferences["terminology"]["entries"]
        self.expert = LocalExpert(preferences) if preferences["translationEngine"] == "ollama" else None
        # IA en ligne facultative (CONFIGURER_IA_EN_LIGNE.vbs) : elle remplace l'expert pour les phrases finales.
        try:
            import cloud_ai
            if cloud_ai.translation_enabled():
                self.expert = cloud_ai.CloudExpert()
        except Exception as error:
            print(f"IA en ligne ignorée : {error}", flush=True)
        self.notices = []
        self.reset_translation_context()
        self.translation_cache = OrderedDict()

    def reset_session(self):
        """Réinitialise fenêtres audio, horodatages, identifiants et cache pour une nouvelle capture."""
        self.translation_cache = OrderedDict()
        self.translation_history = []
        self.translation_pair = None
        self.context = ""
        self.detected_language = None
        self.last_source = None
        self.window = None
        self.window_start = 0.0
        self.window_end = 0.0
        self.uncertain_words = []
        self.last_text = ""
        self.last_language = None
        self.last_duration = 0.0
        self.session_id = uuid.uuid4().hex
        self.segment_number = 0
        self.revision = 0

    def require_languages(self, source, target):
        """Vérifie que la paire demandée possède une route locale ; signale un modèle manquant avant de traduire."""
        if source in NLLB_ROUTED or target in NLLB_ROUTED:
            if not hasattr(self, "african"):
                self.african = AfricanTranslator(ROOT / "models" / "african")
            self.african.require_pair(source, target)
            # Les étapes Argos du pivot français restent vérifiées.
            from african_translation import translation_route
            for backend, a, b in translation_route("fr" if source == "auto" else source, target):
                if backend == "argos":
                    self.require_languages(a, b)
            return
        codes = {target} | ({source} if source != "auto" else set())
        if not codes <= self.languages.keys():
            raise ValueError("Modèle de langue manquant. Pour le chinois, relancez INSTALLER.cmd avec Internet, puis redémarrez le moteur.")
        if source != "auto" and source != target and self.languages[source].get_translation(self.languages[target]) is None:
            raise ValueError("Traduction non installée. Relancez INSTALLER.cmd puis redémarrez le moteur.")

    def translate_text(self, text, language, target, final=False):
        """Traduit un passage : correction personnelle prioritaire, puis expert facultatif ou moteur classique avec glossaire et contexte."""
        self.require_languages(language, target)
        pair = (language, target)
        if pair != self.translation_pair:
            self.reset_translation_context()
            self.translation_pair = pair
        for item in reversed(getattr(self, "corrections", [])):
            if item["source"] == language and item["target"] == target and normalized(item["original"]) == normalized(text):
                return item["translation"]
        if language == target:
            return text
        if final:
            # Traductions apprises par GUELAGLOU (sous-titres de videos et de sites, corrections) : partagees par
            # GUELAGLOU Video, GUELAGLOU Direct et l'extension Chrome (meme memoire, apprentissage.sqlite3).
            try:
                import apprentissage
                learned = apprentissage.memoire().chercher(text, language, target)
                if learned:
                    return learned
            except Exception:
                pass
        model_text = translation_input(text, language, getattr(self, "session_domain", "general"))
        african_pair = language in NLLB_ROUTED or target in NLLB_ROUTED
        if african_pair:
            def classic(value, a, b):
                hypotheses = self.languages[a].get_translation(self.languages[b]).hypotheses(value, num_hypotheses=1)
                return hypotheses[0].value.strip() if hypotheses else ""
            translator = AfricanTranslation(self.african, language, target, classic)
        else:
            translator = self.languages[language].get_translation(self.languages[target])
        # Phrases finales fr/en/es : NLLB-200 (meilleure qualite), l'ancien moteur en secours.
        nllb_final = (not african_pair and final and language in NLLB_PREFERRED and target in NLLB_PREFERRED
                      and hasattr(self, "african") and self.african.available("nllb"))
        if nllb_final:
            translator = NllbFirst(self.african, language, target, translator)
        matches = matching_terms(getattr(self, "terminology", []), model_text, language, target, getattr(self, "session_domain", "general"))
        key = (text.strip(), language, target, final, tuple(self.translation_history) if final else ())
        if key in self.translation_cache:
            self.translation_cache.move_to_end(key)
            return self.translation_cache[key]
        def plain(value):
            if final and self.translation_history and not african_pair and not nllb_final:
                try:
                    contextual = contextual_translation(translator, value, self.translation_history)
                    if contextual:
                        return contextual
                except (RuntimeError, ValueError, TypeError):
                    pass
            hypotheses = translator.hypotheses(value, num_hypotheses=1)
            return hypotheses[0].value.strip() if hypotheses else ""
        expert = getattr(self, "expert", None)
        if final and expert and not african_pair:
            value = expert.translate(model_text, language, target, self.session_domain, matches, self.translation_history)
            if expert.warning:
                self.notices.append(expert.warning)
                expert.warning = None
            if value:
                self.cache_translation(key, value)
                return value
        if matches:
            value = translate_with_terms(model_text, matches, plain)
            self.cache_translation(key, value)
            return value
        if final and self.translation_history and not african_pair and not nllb_final:
            try:
                contextual = contextual_translation(translator, model_text, self.translation_history)
            except (RuntimeError, ValueError, TypeError):
                # Une reprise contextuelle ne doit pas interrompre la capture.
                contextual = None
            if contextual:
                self.cache_translation(key, contextual)
                return contextual
        hypotheses = translator.hypotheses(model_text, num_hypotheses=1)
        value = hypotheses[0].value.strip() if hypotheses else ""
        # Ne pas mémoriser une absence de traduction : une révision peut réessayer.
        self.cache_translation(key, value)
        return value

    def cache_translation(self, key, value):
        """Mémorise une traduction dans un cache borné et ajoute les avis heuristiques de relecture pour les passages finaux."""
        if value:
            if key[3]:
                issues = translation_issues(key[0], value, key[1], key[2])
                matches = matching_terms(getattr(self, 'terminology', []), key[0], key[1], key[2], getattr(self, 'session_domain', 'general'))
                if any(item['translation'] not in value for _, _, item in matches):
                    issues.append('terminology')
                if issues:
                    labels = {'numbers': 'chiffres', 'negation': 'négation', 'terminology': 'termes du glossaire', 'empty': 'texte absent'}
                    self.notices.append('Traduction à relire : vérifiez ' + ', '.join(labels[item] for item in issues) + '. Ces contrôles ne garantissent pas le sens.')
            self.translation_cache[key] = value
            if len(self.translation_cache) > 64:
                self.translation_cache.popitem(last=False)

    def take_notices(self):
        """Retourne les avis de traduction accumulés et vide leur file pour éviter de les afficher deux fois."""
        notices, self.notices = self.notices, []
        return notices

    def reset_translation_context(self):
        """Efface les deux passages précédents et la paire de langues courante."""
        self.translation_history = []
        self.translation_pair = None

    def remember_translation(self, original, translated, language, target, bounded, uncertain=()):
        # Garder uniquement des passages terminés, courts et reconnus sans
        # mot signalé incertain. Les fragments forcés ne deviennent pas contexte.
        """Conserve au plus deux passages complets et fiables comme contexte ; ignore les fragments incertains ou forcés."""
        if translated and not bounded and not uncertain and language != target:
            self.translation_history.append((translation_input(original, language, getattr(self, "session_domain", "general")), translated))
            self.translation_history = self.translation_history[-2:]
            while self.translation_history and sum(len(a) + len(b) for a, b in self.translation_history) > 700:
                self.translation_history.pop(0)
        else:
            self.translation_history = []

    def translate_final_caption(self, text, language, target, bounded):
        """Traduit un passage final puis enregistre son contexte pour le passage suivant."""
        translated = self.translate_text(text, language, target, final=True)
        self.remember_translation(text, translated, language, target, bounded)
        return translated

    # ---- Phase 1 : traduction de textes et pages web, phrase par phrase, avec memoire.
    def translation_tag(self, language, target):
        """Nom du traducteur qui produira la traduction (sert de cle a la memoire)."""
        expert = getattr(self, "expert", None)
        if expert and not (language in NLLB_ROUTED or target in NLLB_ROUTED):
            # IA en ligne (cloud_ai.CloudExpert) ou expert local (Ollama) : un passage entier, une seule requete.
            if type(expert).__name__ == "CloudExpert":
                import cloud_ai
                return "cloud:" + cloud_ai.describe()
            return "cloud:expert-local"
        # Le suffixe change quand la methode de traduction change : la memoire ne ressert pas d'anciens resultats.
        return ("nllb" if hasattr(self, "african") and self.african.available("nllb") else "argos") + ":phrases-v2"

    SHORT_SENTENCE = 24    # en dessous (fr/en/es), Argos traduit mieux que NLLB (« Bonjour M. Dupont. ») ;
                           # a 40, « Which party is going to lose? » devenait « Quelle fête… » (teste le 15/12/2026)

    def sentence_groups(self, sentences):
        """Une phrase par groupe : NLLB saute parfois une phrase quand on lui en donne plusieurs
        (verifie sur le PC le 15/12/2026). Les separateurs vides de tete restent seuls."""
        return [(sentence, separator, [(sentence, separator)]) for sentence, separator in sentences]

    def translate_sentence(self, sentence, language, target):
        """Traduit une phrase. Paires fr/en/es : phrase tres courte -> Argos ; sinon NLLB, et Argos
        si NLLB rend une traduction anormalement courte (phrase perdue)."""
        frequent = language in NLLB_PREFERRED and target in NLLB_PREFERRED
        if frequent and len(sentence.strip()) < self.SHORT_SENTENCE:
            return self.translate_text(sentence, language, target, final=False) or sentence
        value = self.translate_text(sentence, language, target, final=True) or sentence
        if frequent and self.too_short(sentence, value, language, target):
            other = self.translate_text(sentence, language, target, final=False)
            if other and len(other) > len(value):
                value = other
        return value

    def too_short(self, source_text, value, language, target):
        """Vrai si la traduction semble avoir perdu une partie (beaucoup plus courte que l'original)."""
        if {language, target} & {"zh", "ja", "ko"}:
            return False
        return len(value.strip()) < 0.55 * len(source_text.strip())

    def translate_passage(self, text, language, target):
        """Traduit un passage de page web : decoupe en phrases (decoupage_phrases.py), reprend les phrases
        deja traduites dans la memoire (memoire_traductions.py) et ne traduit que les nouvelles.
        En cas de probleme imprevu, l'ancienne methode (translate_final_caption) est utilisee."""
        try:
            return self._translate_passage(text, language, target)
        except ValueError:
            raise                                  # langue absente, texte invalide : meme message qu'avant
        except Exception as error:
            print(f"Traduction par phrases indisponible ({error}) : ancienne methode utilisee.", flush=True)
            return self.translate_final_caption(text, language, target, False)

    def _translate_passage(self, text, language, target):
        from decoupage_phrases import split_sentences
        from memoire_traductions import TranslationMemory
        if not hasattr(self, "memory"):
            self.memory = TranslationMemory()
        self.require_languages(language, target)
        if language == target:
            return text
        tag = self.translation_tag(language, target)
        # Correction personnelle du passage entier : toujours prioritaire.
        for item in reversed(getattr(self, "corrections", [])):
            if item["source"] == language and item["target"] == target and normalized(item["original"]) == normalized(text):
                return item["translation"]
        known = self.memory.get(text, language, target, tag)
        if known:
            return known
        if tag.startswith("cloud:"):
            # IA en ligne : le passage entier en un seul appel (garde le contexte, coute moins de requetes).
            value = self.translate_final_caption(text, language, target, False)
            self.memory.put(text, value, language, target, tag)
            return value
        pieces = []
        notices_before = len(self.notices)
        for group, separator, parts in self.sentence_groups(split_sentences(text)):
            if not re.search(r"[^\W\d_]", group):           # pas de lettre (nombre, tiret...) : inchange
                pieces.append((group, separator))
                continue
            value = self.memory.get(group, language, target, tag)
            if not value:
                value = self.translate_sentence(group, language, target)
                self.remember_translation(group, value, language, target, False)
                if value != group:
                    self.memory.put(group, value, language, target, tag)
            pieces.append((value, separator))
        # Les avis de relecture repetes pour chaque phrase ne sont affiches qu'une fois.
        self.notices[notices_before:] = list(dict.fromkeys(self.notices[notices_before:]))
        out = []
        for index, (value, separator) in enumerate(pieces):
            if target in ("zh", "ja") and "\n" not in separator:
                separator = ""                               # pas d'espace entre phrases chinoises/japonaises
                if index < len(pieces) - 1 and value and value[-1] not in "。！？.!?」』）)":
                    value += "。"                            # point japonais/chinois si le modele l'a oublie
            elif language in ("zh", "ja") and not separator and index < len(pieces) - 1:
                separator = " "
            out.append(value + separator)
        value = "".join(out)
        if value.strip():
            self.memory.put(text, value, language, target, tag)
        return value

    def result(self, original, language, target, final, bounded=False):
        """Construit une mise à jour de sous-titre avec identifiant, révision, état final, langues et repères temporels."""
        self.revision += 1
        tokens = set(recognition_tokens(original))
        uncertain = [word for word in self.uncertain_words if tokens.intersection(recognition_tokens(word))]
        translated = (self.translate_text(original, language, target, final=final)
                      if final or getattr(self, "translate_drafts", True) else "")
        if final:
            self.remember_translation(original, translated, language, target, bounded, uncertain)
        return {"id": f"{self.session_id}-{self.segment_number}",
                "revision": self.revision, "original": original,
                "translation": translated,
                "final": final, "bounded": bounded, "sourceLanguage": language, "targetLanguage": target,
                "start": self.window_start, "end": self.window_end, "timing": "capture",
                "uncertainWords": uncertain, "origin": "audio"}

    def advance(self, original):
        """Avance le contexte de reconnaissance et efface le passage audio déjà finalisé."""
        self.context = (self.context + " " + original).strip()[-self.context_limit:]
        self.segment_number += 1
        self.revision = 0
        self.last_text = ""
        self.last_duration = 0.0

    def process(self, audio: bytes, source: str, target: str):
        """Réévalue une fenêtre audio courte ; les mises à jour partagent un ID."""
        import numpy as np
        if source in AFRICAN_LANGUAGES:
            raise ValueError("Dioula, baoulé et wolof en langue source nécessitent les sous-titres accessibles du lecteur. La reconnaissance audio de ces langues n’est pas disponible.")
        if target not in LANGUAGES:
            raise ValueError("Langue cible non prise en charge")
        if source not in AUDIO_LANGUAGES | {"auto"}:
            # 18/12/2026 : les 202 langues de NLLB-200 se traduisent, mais Whisper n'en ecoute qu'une partie
            # (langues_nllb.WHISPER). Pour les autres, il faut des sous-titres ou du texte.
            raise ValueError("La reconnaissance de la voix n’est pas disponible pour cette langue : choisissez "
                             "« Sous-titres accessibles du lecteur » ou traduisez la page.")
        self.require_languages(source, target)
        self.prepare_recognition()
        if source != self.last_source:
            self.reset_session()
            self.last_source = source
        waveform = self.audio_decoder(io.BytesIO(audio), sampling_rate=16000)
        if not len(waveform) or len(waveform) > 16000 * 12:
            raise ValueError("Extrait audio vide ou trop long ; relancez la capture.")
        previous_window = self.window
        self.window = waveform if self.window is None else np.concatenate((self.window, waveform))
        duration = len(self.window) / 16000
        self.window_end = self.window_start + duration
        # Un fichier entièrement nul ne contient aucune parole à reconnaître.
        # Garder le temps capturé, finaliser le texte déjà disponible et éviter
        # une nouvelle inférence. Une fenêtre encore non reconnue reste analysée.
        if not np.count_nonzero(waveform) and (previous_window is None or self.last_text):
            events = self.finish(target)
            self.window = None
            self.window_start = self.window_end
            return events
        language = source if source != "auto" else self.detected_language
        prompt = " ".join(part for part in (self.vocabulary, getattr(self, "session_vocabulary", ""), self.context) if part) or None
        learned_words = self.learned_vocabulary(language)
        # Recherche plus large facultative, sans télécharger ni forcer un modèle lourd.
        beam = max(self.beam_size, 5) if getattr(self, "recognition_quality", "balanced") == "precise" else self.beam_size
        options = dict(language=language, beam_size=beam,
            temperature=0.0, initial_prompt=prompt, word_timestamps=True,
            hotwords=" ".join(part for part in (getattr(self, "session_vocabulary", ""), learned_words) if part) or None,
            vad_filter=True, vad_parameters={"threshold": 0.35, "speech_pad_ms": 400},
            condition_on_previous_text=False, hallucination_silence_threshold=2.0,
            no_repeat_ngram_size=0, repetition_penalty=1.05)
        segments, info = self.recognize(self.window, options)
        # Passages inventes sur la musique ou le silence, puis boucles de repetition.
        segments = [segment for segment in segments if not suspicious_segment(segment)]
        original, looped = collapse_repetitions(" ".join(segment.text.strip() for segment in segments).strip())
        if looped:
            # Le contexte repete entretient la boucle : repartir sans lui.
            self.context = ""
        if not original and getattr(self, "cloud_speech", None) is None and duration >= 3 and loudness(self.window) > 0.02:
            # Chant ou parole sur de la musique : le detecteur de voix les prend pour du bruit.
            # Relire sans ce detecteur, en ecartant les phrases inventees sur la musique seule.
            sung_options = dict(options, vad_filter=False)
            sung_options.pop("vad_parameters", None)
            sung, sung_info = self.recognize(self.window, sung_options)
            sung = [segment for segment in sung if not suspicious_segment(segment) and not noise_text(segment.text)]
            sung_text, sung_loop = collapse_repetitions(" ".join(segment.text.strip() for segment in sung).strip())
            if sung_text:
                segments, info, original, looped = sung, sung_info, sung_text, sung_loop
        detected = info.language if language is None else language
        # Detection automatique : on garde les 25 langues d'avant (AUTO_DETECT_LANGUAGES), plus fiables avec
        # les petits modeles Whisper ; une langue choisie par l'utilisateur peut etre toute langue Whisper.
        if detected not in (AUTO_DETECT_LANGUAGES if language is None else AUDIO_LANGUAGES):
            # Laisser une nouvelle chance au prochain extrait, avec plus de contexte.
            if duration >= 12:
                self.window = None
                self.window_start = self.window_end
            return []
        if source == "auto" and getattr(info, "language_probability", 0.0) >= 0.8:
            self.detected_language = detected
        self.last_language = detected
        if not original:
            events = self.finish(target)
            self.window = None
            self.window_start = self.window_end
            return events
        words = [word for segment in segments for word in (getattr(segment, "words", None) or [])]
        if looped:
            # Les mots ne correspondent plus au texte nettoye : pas de coupe intermediaire.
            words = []
        self.uncertain_words = [word.word.strip() for word in words if getattr(word, "probability", 1) < 0.5][:30]
        last_end = words[-1].end if words else max(getattr(segment, "end", duration) for segment in segments)
        # Finaliser après une pause audible, plutôt qu'à chaque ponctuation ajoutée
        # artificiellement par Whisper à la fin d'un petit fichier audio.
        silence = duration - last_end
        has_ending = bool(re.search(r'[.!?。！？](?:["”»])?$', original))
        # Une petite pause au milieu d'une phrase non ponctuée conserve la fenêtre
        # afin que la traduction suivante puisse utiliser la suite du propos.
        paused = silence >= 0.7 and has_ending
        long_pause = silence >= 1.5
        if paused or long_pause or duration >= 12:
            event = self.result(original, detected, target, True, bounded=not (paused and has_ending))
            self.advance(original)
            self.window = None
            self.window_start = self.window_end
            return [event]
        # Publier le premier passage stable, sans attendre une longue phrase.
        # Les frontières intermédiaires restent prudentes et répétées ; aucune
        # coupure arbitraire toutes les N secondes ni garantie de sens parfait.
        normalized_previous = recognition_tokens(self.last_text)
        cut = None
        for index, word in enumerate(words):
            if not re.search(r'[.!?。！？,;](?:["”»])?$', word.word.strip()):
                continue
            prefix = "".join(item.word for item in words[:index + 1]).strip()
            tokens = recognition_tokens(prefix)
            sentence_end = bool(re.search(r'[.!?。！？](?:["”»])?$', prefix))
            following = "".join(item.word for item in words[index + 1:]).strip()
            if not sentence_end and not stable_passage_boundary(prefix, self.last_text, following, detected):
                continue
            if not sentence_end and any(getattr(item, 'probability', 1) < .65 for item in words[:index + 1]):
                continue
            if tokens and normalized_previous[:len(tokens)] == tokens and word.end <= self.last_duration - 0.25:
                cut = (index, prefix, word.end)
                break
        events = []
        if cut is not None:
            index, prefix, end = cut
            complete_end = self.window_end
            self.window_end = self.window_start + end
            events.append(self.result(prefix, detected, target, True))
            self.window_start = self.window_end
            self.window_end = complete_end
            self.advance(prefix)
            self.window = self.window[min(len(self.window), int(end * 16000)):]
            original = "".join(item.word for item in words[index + 1:]).strip()
            duration -= end
        if original:
            events.append(self.result(original, detected, target, False))
            self.last_text = original
            self.last_duration = duration
        return events

    def finish(self, target):
        """Stabilise la dernière proposition disponible à l'arrêt explicite."""
        if not self.last_text or self.last_language not in LANGUAGES:
            return []
        event = self.result(self.last_text, self.last_language, target, True, bounded=True)
        self.advance(self.last_text)
        self.window = None
        self.window_start = self.window_end
        return [event]
