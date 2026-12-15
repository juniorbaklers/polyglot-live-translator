# GUIDE -- decoupage d'un texte en phrases avant traduction (Phase 1).
#  - split_sentences(text) -> liste de (phrase, separateur) ; "".join(p + s) redonne le texte d'origine.
#  - ABREVIATIONS : mots suivis d'un point qui NE terminent PAS une phrase (M., Dr., etc., e.g....).
#    Ajouter une abreviation ici si une coupure tombe au mauvais endroit.
#  - LONGUEUR_MAX : une phrase plus longue est recoupee sur ; : ou , pour rester dans ce que
#    NLLB et Argos traduisent bien (au-dela, la qualite baisse).
"""Decoupage en phrases sans modele ni Internet (expressions regulieres uniquement)."""
import re

# Abreviations courantes (en minuscules, sans le point final).
ABREVIATIONS = {
    # francais
    "m", "mm", "mme", "mmes", "mlle", "dr", "pr", "me", "st", "ste", "etc", "cf", "p", "pp", "vol", "chap",
    "env", "av", "apr", "j.-c", "n°", "no", "fig", "tél", "tel", "art", "min", "max", "éd", "ed",
    # anglais
    "mr", "mrs", "ms", "prof", "sr", "jr", "vs", "e.g", "i.e", "approx", "dept", "est", "inc", "ltd", "co",
    "corp", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "u.s", "u.k",
    "a.m", "p.m", "no", "op", "al",
    # espagnol / portugais / allemand
    "sra", "srta", "ud", "uds", "dra", "z.b", "bzw", "usw", "ca", "nr", "sr",
}
# Abreviations qui terminent souvent une phrase : coupure si la suite commence par une majuscule.
FIN_POSSIBLE = {"etc", "inc", "ltd", "co", "corp", "al", "usw", "bzw"}
LONGUEUR_MAX = 400

# Fin de phrase : . ! ? … (+ guillemets/parentheses fermants), ou ponctuation asiatique/arabe/hindi.
_FIN = re.compile(r'([.!?…]+(?:[ \u00a0\u202f]?["»”’)\]])*)(\s+)|([。！？؟।]+["»”’）)]*)(\s*)|(\n+)(\s*)')


def _fin_valide(texte_avant, suite):
    """Vrai si le point trouve termine vraiment la phrase (pas une abreviation, une initiale, un nombre)."""
    mot = re.search(r"([\w.\-°]+)\.$", texte_avant)
    if mot:
        brut = mot.group(1).lower()
        if brut in FIN_POSSIBLE and suite[:1].isupper():
            return True
        if brut in ABREVIATIONS or brut.rstrip(".") in ABREVIATIONS:
            return False
        if len(brut) == 1 and brut.isalpha():          # initiale : « J. Dupont »
            return False
    # La phrase suivante commence normalement par une majuscule, un chiffre, un guillemet ou un tiret.
    if suite and suite[0].islower():
        return False
    return True


def _recouper(phrase):
    """Recoupe une phrase trop longue sur ; : puis , (en gardant les separateurs)."""
    if len(phrase) <= LONGUEUR_MAX:
        return [(phrase, "")]
    for signe in (";", ":", ","):
        morceaux = re.split(r"(?<=" + re.escape(signe) + r")(\s+)", phrase)
        if len(morceaux) > 1:
            resultat, courant = [], ""
            for i in range(0, len(morceaux), 2):
                texte = morceaux[i]
                espace = morceaux[i + 1] if i + 1 < len(morceaux) else ""
                if courant and len(courant) + len(texte) > LONGUEUR_MAX:
                    resultat.append(courant)
                    courant = ""
                courant += texte + espace
            if courant:
                resultat.append(courant)
            if len(resultat) > 1:
                sortie = []
                for morceau in resultat:
                    contenu = morceau.rstrip()
                    sous = _recouper(contenu)
                    sous[-1] = (sous[-1][0], sous[-1][1] + morceau[len(contenu):])
                    sortie.extend(sous)
                return sortie
    # Aucun signe : coupure sur un espace pres de la limite.
    coupe = phrase.rfind(" ", 0, LONGUEUR_MAX)
    if coupe <= 0:                                       # mot sans espace (adresse, code...) : coupe nette
        return [(phrase[:LONGUEUR_MAX], "")] + _recouper(phrase[LONGUEUR_MAX:])
    reste = phrase[coupe:]
    espaces = len(reste) - len(reste.lstrip())
    return [(phrase[:coupe], reste[:espaces])] + _recouper(reste[espaces:])


def split_sentences(text):
    """Decoupe le texte en [(phrase, separateur)] ; la concatenation redonne exactement le texte."""
    if not text:
        return []
    morceaux, debut, position = [], 0, 0
    while True:
        trouve = _FIN.search(text, position)
        if not trouve:
            break
        if trouve.group(5) is not None:                  # retour a la ligne : toujours une coupure
            fin_phrase, fin_sep = trouve.start(5), trouve.end()
        elif trouve.group(1) is not None:
            fin_phrase, fin_sep = trouve.end(1), trouve.end()
            # Un retour a la ligne apres le point coupe toujours, meme apres une abreviation.
            if "\n" not in trouve.group(2) and not _fin_valide(text[debut:fin_phrase], text[fin_sep:fin_sep + 1]):
                position = trouve.end()
                continue
        else:
            fin_phrase, fin_sep = trouve.end(3), trouve.end()
        if fin_phrase > debut:
            morceaux.append((text[debut:fin_phrase], text[fin_phrase:fin_sep]))
        elif morceaux:
            phrase, sep = morceaux[-1]
            morceaux[-1] = (phrase, sep + text[debut:fin_sep])
        else:
            morceaux.append(("", text[debut:fin_sep]))
        debut = position = fin_sep
        if position >= len(text):
            break
    if debut < len(text):
        morceaux.append((text[debut:], ""))
    # Les espaces de tete restent dans le separateur precedent ; chaque phrase est recoupee si trop longue.
    resultat = []
    for phrase, sep in morceaux:
        tete = len(phrase) - len(phrase.lstrip())
        if tete:
            if resultat:
                resultat[-1] = (resultat[-1][0], resultat[-1][1] + phrase[:tete])
            else:
                resultat.append(("", phrase[:tete]))
            phrase = phrase[tete:]
        if not phrase:                                   # separateur seul (lignes vides)
            if resultat:
                resultat[-1] = (resultat[-1][0], resultat[-1][1] + sep)
            else:
                resultat.append(("", sep))
            continue
        parts = _recouper(phrase)
        parts[-1] = (parts[-1][0], parts[-1][1] + sep)
        resultat.extend(parts)
    return resultat
