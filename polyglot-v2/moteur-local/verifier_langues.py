# GUIDE -- verification des 202 langues de NLLB-200 (18/12/2026) : VERIFIER_LANGUES.cmd.
#  1. Controle rapide : chaque code de langues_nllb.py a-t-il son jeton dans le modele installe ?
#  2. Essai reel : traduit « Bonjour, comment allez-vous ? » du francais vers CHAQUE langue avec le vrai
#     moteur (african_translation.AfricanTranslator, comme pendant une traduction), puis note le resultat.
#  Le rapport est ecrit dans verification-langues.txt (a cote de ce fichier). Duree : 2 a 5 minutes.
#  Hors ligne : aucun telechargement.
"""Vérifie que NLLB-200 accepte et traduit chaque langue de GUELAGLOU."""
import time
from pathlib import Path

import langues_nllb
from african_translation import AfricanTranslator

ENGINE = Path(__file__).resolve().parent
PHRASE = "Bonjour, comment allez-vous ?"


def main():
    lignes = [f"Vérification des langues de GUELAGLOU — {time.strftime('%d/%m/%Y %H:%M')}", ""]
    absents = langues_nllb.verifier_codes_nllb()
    if absents is None:
        print("NLLB-200 n'est pas installé : double-cliquez d'abord sur INSTALLER_NLLB.cmd.")
        return 1
    lignes.append("Jetons absents du modèle : " + (", ".join(absents) if absents else "aucun (tous acceptés)"))
    traducteur = AfricanTranslator(ENGINE / "models" / "african")
    ok, erreurs = 0, []
    for code, jeton, nom, _w in langues_nllb.LANGUES:
        if code in ("fr",) or code in langues_nllb.HORS_NLLB:
            continue
        try:
            texte = traducteur.direct(PHRASE, "nllb", "fr", code)
            ok += 1
            lignes.append(f"OK      {code:<9} {jeton:<9} {nom} : {texte}")
        except Exception as erreur:            # une langue en echec n'arrete pas les autres
            erreurs.append(code)
            lignes.append(f"ECHEC   {code:<9} {jeton:<9} {nom} : {erreur}")
        print(lignes[-1], flush=True)
    lignes += ["", f"{ok} langues traduites, {len(erreurs)} en échec" + (f" : {', '.join(erreurs)}" if erreurs else ".")]
    (ENGINE / "verification-langues.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(lignes[-1])
    print("Rapport : moteur-local\\verification-langues.txt")
    return 0 if not erreurs else 1


if __name__ == "__main__":
    raise SystemExit(main())
