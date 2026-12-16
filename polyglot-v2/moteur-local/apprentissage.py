# GUIDE -- ce que GUELAGLOU apprend des videos sous-titrees et de vos corrections.
#  - Fichier : moteur-local/apprentissage.sqlite3 (reste sur ce PC, jamais envoye).
#  - paires      : phrase reconnue (langue parlee) -> bonne traduction (sous-titres de la video, piste,
#                  fichier .srt, ou correction faite a la main). Reprise telle quelle, ou si une phrase
#                  est tres proche (similarite >= SEUIL), la fois suivante.
#  - vocabulaire : noms propres et mots rares vus dans de vraies transcriptions -> donnes a Whisper
#                  (« hotwords ») pour qu'il les reconnaisse mieux.
#  - corpus()    : exporte toutes les paires (TSV / JSONL) pour un futur reentrainement des modeles.
#  - Les modeles d'IA eux-memes (Whisper, NLLB) ne sont pas modifies : c'est une memoire qui s'enrichit.
# Licence : SQLite (domaine public), difflib (bibliotheque standard de Python).
"""Memoire d'apprentissage de GUELAGLOU : paires de traduction et vocabulaire."""
import difflib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path

FICHIER = Path(__file__).resolve().parent / "apprentissage.sqlite3"
SEUIL = 0.9                    # similarite minimale pour reprendre une phrase « presque identique »
ORIGINES = {"video": "sous-titres incrustés", "piste": "piste de sous-titres", "fichier": "fichier de sous-titres",
            "correction": "correction manuelle", "site": "sous-titres d'un site (lien)",
            "doublage": "doublage d'un site (lien)"}
MOTS_COURANTS = {"le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "the", "a", "an", "and", "or", "of", "to",
                 "in", "on", "is", "it", "i", "you", "we", "they", "he", "she", "this", "that", "je", "tu", "il", "elle",
                 "nous", "vous", "ils", "elles", "ce", "cet", "cette", "mais", "so", "but", "now", "well", "oh", "ok", "okay"}


INVISIBLES = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")
# Qui l'emporte quand deux sources donnent une traduction differente pour la meme phrase :
# correction a la main > sous-titres ecrits (fichier, piste, site, video) > doublage d'un site (reconnu par Whisper).
PRIORITE = {"correction": 3, "fichier": 2, "piste": 2, "site": 2, "video": 2, "doublage": 1}


def propre(texte):
    """Retire les caracteres invisibles et les tirets de dialogue des sous-titres (« - Bonjour »)."""
    texte = INVISIBLES.sub("", texte or "")
    texte = re.sub(r"(^|\s)[-–—]\s+", r"\1", texte)
    return re.sub(r"\s+", " ", texte).strip()


def normaliser(texte):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", texte.lower())).strip()


class Apprentissage:
    def __init__(self, fichier=FICHIER):
        self.fichier = Path(fichier)
        self.verrou = threading.Lock()
        self.base = None
        self.cache = {}            # (source, cible) -> {texte normalise: traduction}

    def _ouvrir(self):
        if self.base is None:
            self.base = sqlite3.connect(str(self.fichier), check_same_thread=False, timeout=5)
            self.base.execute("PRAGMA journal_mode=WAL")
            self.base.execute("""CREATE TABLE IF NOT EXISTS paires (
                source TEXT, cible TEXT, cle TEXT, texte TEXT, traduction TEXT, origine TEXT, video TEXT,
                date REAL, compte INTEGER DEFAULT 1, PRIMARY KEY (source, cible, cle))""")
            self.base.execute("""CREATE TABLE IF NOT EXISTS vocabulaire (
                langue TEXT, mot TEXT, compte INTEGER DEFAULT 1, date REAL, PRIMARY KEY (langue, mot))""")
        return self.base

    # ---- apprendre
    def apprendre(self, paires, source, cible, origine="video", video=""):
        """paires = [(phrase reconnue, bonne traduction)]. Une correction manuelle remplace toujours l'ancienne."""
        n = 0
        with self.verrou:
            base = self._ouvrir()
            for texte, traduction in paires:
                texte, traduction = propre(texte), propre(traduction)
                cle = normaliser(texte)
                if len(cle) < 2 or not traduction or normaliser(traduction) == cle and source != cible:
                    continue
                ancien = base.execute("SELECT origine FROM paires WHERE source=? AND cible=? AND cle=?",
                                      (source, cible, cle)).fetchone()
                if ancien and PRIORITE.get(ancien[0], 2) > PRIORITE.get(origine, 2):
                    continue                     # une source plus sure a deja donne sa traduction
                base.execute("""INSERT INTO paires (source, cible, cle, texte, traduction, origine, video, date)
                                VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source, cible, cle) DO UPDATE SET
                                traduction=excluded.traduction, origine=excluded.origine, video=excluded.video,
                                date=excluded.date, compte=compte+1""",
                             (source, cible, cle, texte, traduction, origine, str(video), time.time()))
                n += 1
            base.commit()
            self.cache.pop((source, cible), None)
        return n

    def apprendre_vocabulaire(self, textes, langue):
        """Noms propres et mots rares (majuscule au milieu d'une phrase, trait d'union, chiffres)."""
        mots = []
        for texte in textes:
            for i, mot in enumerate(re.findall(r"[\w][\w'\-]*", texte)):
                propre = (i > 0 and mot[:1].isupper() and mot.lower() not in MOTS_COURANTS) or ("-" in mot and mot[:1].isupper())
                if propre and len(mot) >= 3:
                    mots.append(mot)
        with self.verrou:
            base = self._ouvrir()
            for mot in mots:
                base.execute("""INSERT INTO vocabulaire (langue, mot, date) VALUES (?,?,?)
                                ON CONFLICT(langue, mot) DO UPDATE SET compte=compte+1, date=excluded.date""",
                             (langue, mot, time.time()))
            base.commit()
        return len(mots)

    # ---- utiliser
    def _paires(self, source, cible):
        if (source, cible) not in self.cache:
            with self.verrou:
                lignes = self._ouvrir().execute("SELECT cle, traduction FROM paires WHERE source=? AND cible=?",
                                                (source, cible)).fetchall()
            self.cache[(source, cible)] = {cle: propre(traduction) for cle, traduction in lignes}
        return self.cache[(source, cible)]

    def chercher(self, texte, source, cible):
        """Traduction apprise pour cette phrase (identique ou tres proche), sinon None."""
        try:
            paires = self._paires(source, cible)
        except sqlite3.Error:
            return None
        if not paires:
            return None
        cle = normaliser(texte)
        if cle in paires:
            return paires[cle]
        if len(cle) < 12:
            return None                          # phrases courtes : seulement si identiques
        n = len(cle)
        candidats = [k for k in paires if abs(len(k) - n) <= max(3, n * 0.12)]
        proches = difflib.get_close_matches(cle, candidats, n=1, cutoff=SEUIL)
        return paires[proches[0]] if proches else None

    def mots_cles(self, langue, nombre=40):
        """Vocabulaire appris a donner a Whisper (les plus frequents)."""
        try:
            with self.verrou:
                lignes = self._ouvrir().execute("SELECT mot FROM vocabulaire WHERE langue=? ORDER BY compte DESC, date DESC LIMIT ?",
                                                (langue, nombre)).fetchall()
            return [l[0] for l in lignes]
        except sqlite3.Error:
            return []

    def statistiques(self):
        with self.verrou:
            base = self._ouvrir()
            paires = base.execute("SELECT origine, COUNT(*) FROM paires GROUP BY origine").fetchall()
            mots = base.execute("SELECT COUNT(*) FROM vocabulaire").fetchone()[0]
        return {"paires": dict(paires), "vocabulaire": mots}

    def corpus(self, chemin):
        """Exporte toutes les paires apprises (.tsv ou .jsonl) pour un futur reentrainement."""
        chemin = Path(chemin)
        with self.verrou:
            lignes = self._ouvrir().execute("SELECT source, cible, texte, traduction, origine, video FROM paires").fetchall()
        with open(chemin, "w", encoding="utf-8") as sortie:
            for source, cible, texte, traduction, origine, video in lignes:
                if chemin.suffix == ".jsonl":
                    sortie.write(json.dumps({"source": source, "cible": cible, "texte": texte, "traduction": traduction,
                                             "origine": origine}, ensure_ascii=False) + "\n")
                else:
                    sortie.write("\t".join((source, cible, texte.replace("\t", " "), traduction.replace("\t", " "), origine)) + "\n")
        return len(lignes)


_instance = None


def memoire():
    global _instance
    if _instance is None:
        _instance = Apprentissage()
    return _instance
