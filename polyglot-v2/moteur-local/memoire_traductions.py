# GUIDE -- memoire des traductions (Phase 1).
#  - Fichier : moteur-local/memoire_traductions.sqlite3 (cree tout seul, reste sur le PC).
#  - Cle : langue source + langue cible + traducteur ("local" ou "cloud:<service>") + phrase normalisee.
#    Changer de traducteur ne reutilise donc pas les anciennes traductions de l'autre.
#  - MAX_LIGNES : au-dela, les traductions les moins utilisees recemment sont oubliees.
#  - Vider la memoire : EFFACER_MEMOIRE_TRADUCTIONS.cmd (ou memoire.clear()).
#  - Desactiver : variable d'environnement POLYGLOT_MEMOIRE=0.
"""Memoire SQLite des traductions deja faites (licence SQLite : domaine public)."""
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

FICHIER = Path(__file__).resolve().parent / "memoire_traductions.sqlite3"
MAX_LIGNES = 200_000


def normaliser(texte):
    """Phrase comparee sans espaces en trop (la casse et la ponctuation comptent : elles changent le sens)."""
    return re.sub(r"\s+", " ", texte).strip()


class TranslationMemory:
    def __init__(self, fichier=FICHIER):
        self.fichier = Path(fichier)
        self.verrou = threading.Lock()          # le serveur traduit dans plusieurs fils
        self.connexion = None
        self.ajouts = 0
        self.actif = os.environ.get("POLYGLOT_MEMOIRE", "1") != "0"

    def _ouvrir(self):
        if self.connexion is None:
            self.connexion = sqlite3.connect(str(self.fichier), check_same_thread=False, timeout=5)
            self.connexion.execute("PRAGMA journal_mode=WAL")
            self.connexion.execute("""CREATE TABLE IF NOT EXISTS traductions (
                source TEXT, cible TEXT, traducteur TEXT, texte TEXT, traduction TEXT,
                utilise REAL, compte INTEGER DEFAULT 1,
                PRIMARY KEY (source, cible, traducteur, texte))""")
            self.connexion.execute("CREATE INDEX IF NOT EXISTS par_date ON traductions(utilise)")
        return self.connexion

    def get(self, texte, source, cible, traducteur="local"):
        """Traduction deja connue, ou None. Une erreur de fichier ne bloque jamais la traduction."""
        if not self.actif or not texte.strip():
            return None
        cle = (source, cible, traducteur, normaliser(texte))
        try:
            with self.verrou:
                base = self._ouvrir()
                ligne = base.execute("SELECT traduction FROM traductions WHERE source=? AND cible=? AND traducteur=? AND texte=?",
                                     cle).fetchone()
                if ligne:
                    base.execute("UPDATE traductions SET utilise=?, compte=compte+1 WHERE source=? AND cible=? AND traducteur=? AND texte=?",
                                 (time.time(), *cle))
                    base.commit()
                    return ligne[0]
        except sqlite3.Error as erreur:
            print(f"Memoire des traductions ignoree : {erreur}", flush=True)
        return None

    def put(self, texte, traduction, source, cible, traducteur="local"):
        """Enregistre une traduction (jamais une traduction vide)."""
        if not self.actif or not texte.strip() or not traduction or not traduction.strip():
            return
        try:
            with self.verrou:
                base = self._ouvrir()
                base.execute("INSERT OR REPLACE INTO traductions(source, cible, traducteur, texte, traduction, utilise) VALUES (?,?,?,?,?,?)",
                             (source, cible, traducteur, normaliser(texte), traduction, time.time()))
                self.ajouts += 1
                if self.ajouts % 500 == 0:         # nettoyage de temps en temps
                    base.execute("DELETE FROM traductions WHERE rowid IN (SELECT rowid FROM traductions ORDER BY utilise DESC LIMIT -1 OFFSET ?)",
                                 (MAX_LIGNES,))
                base.commit()
        except sqlite3.Error as erreur:
            print(f"Memoire des traductions ignoree : {erreur}", flush=True)

    def stats(self):
        """Nombre de traductions memorisees."""
        with self.verrou:
            return self._ouvrir().execute("SELECT COUNT(*) FROM traductions").fetchone()[0]

    def clear(self):
        """Vide toute la memoire."""
        with self.verrou:
            base = self._ouvrir()
            base.execute("DELETE FROM traductions")
            base.commit()
            base.execute("VACUUM")


if __name__ == "__main__":
    import sys
    memoire = TranslationMemory()
    if "--effacer" in sys.argv:
        memoire.clear()
        print("Memoire des traductions videe.")
    print("Traductions memorisees :", memoire.stats())
