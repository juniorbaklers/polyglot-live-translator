# GUIDE -- filtres contre les boucles de Whisper (meme phrase repetee sur la musique)
# et contre le bruit transcrit en texte. Les seuils sont dans chaque fonction.
"""Supprime les boucles de repetition que Whisper produit sur la musique ou le silence."""
import re

_SENTENCE = re.compile(r"(?<=[.!?。！？…])\s+")


def _key(text):
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def collapse_repetitions(text):
    """Renvoie (texte nettoye, True si une boucle a ete retiree)."""
    original = (text or "").strip()
    if not original:
        return original, False
    value = original
    # 1. Groupe de mots repete 3 fois ou plus a la suite (avec ou sans ponctuation).
    loop = re.compile(r"(\b.{4,120}?[.!?,;]?)(?:\s*\1){2,}", re.IGNORECASE | re.DOTALL)
    for _ in range(4):
        updated = loop.sub(r"\1", value)
        if updated == value:
            break
        value = updated
    # 2. Phrases identiques : garder la premiere, retirer les suivantes collees ou trop nombreuses.
    sentences = [s for s in _SENTENCE.split(value) if s.strip()]
    kept, counts = [], {}
    for sentence in sentences:
        key = _key(sentence)
        if not key:
            continue
        if kept and _key(kept[-1]) == key:
            continue
        counts[key] = counts.get(key, 0) + 1
        if counts[key] > 2:
            continue
        kept.append(sentence.strip())
    value = " ".join(kept)
    # 3. Mot isole repete (« oui oui oui oui oui ») : au plus deux fois.
    value = re.sub(r"\b(\w+)(?:[\s,]+\1\b){2,}", r"\1 \1", value, flags=re.IGNORECASE)
    value = re.sub(r"\s{2,}", " ", value).strip()
    return value, _key(value) != _key(original)


def suspicious_segment(segment):
    """Passage tres probablement invente (bruit, musique, silence)."""
    ratio = getattr(segment, "compression_ratio", 1.0) or 1.0
    no_speech = getattr(segment, "no_speech_prob", 0.0) or 0.0
    logprob = getattr(segment, "avg_logprob", 0.0) or 0.0
    return ratio > 2.4 or (no_speech > 0.6 and logprob < -0.8) or logprob < -1.3


_NOISE = {"you", "thank you", "thank you so much", "thanks for watching", "thank you for watching", "bye", "merci",
          "merci d avoir regardé", "merci de votre attention", "sous titrage st 501", "sous titres réalisés par la communauté d amara org",
          "subtitles by the amara org community", "music", "musique", "applause", "applaudissements", "gracias", "谢谢"}


def noise_text(text):
    """Texte que Whisper invente souvent sur une musique sans paroles."""
    cleaned = re.sub(r"[♪♫♬*\[\]()]+", " ", text or "")
    key = _key(cleaned)
    if not re.search(r"\w", key):
        return True
    return key in _NOISE or "amara org" in key


def loudness(samples):
    """Niveau sonore moyen d'un extrait (0 = silence)."""
    import numpy as np
    data = np.asarray(samples, dtype=np.float32)
    return float(np.sqrt(np.mean(data * data))) if data.size else 0.0
