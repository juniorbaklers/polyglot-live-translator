# GUELAGLOU (anciennement Polyglot) — version installée : moteur local, extension, GUELAGLOU Vidéo, GUELAGLOU Direct

Ce dossier est la copie exacte de la version qui tourne sur le PC
(`Downloads\Polyglot_Sans_Code_V14`), **sans** les modèles, l'environnement Python ni les clés.

- `moteur-local/` : moteur Python (Whisper, NLLB-200, Argos, voix Piper/MMS, IA en ligne facultative).
- `extension/` : extension Chrome telle qu'installée. `popup.js`, `background.js`, `content.js`, `offscreen.js`
  sont compilés (minifiés) : modifier plutôt `popup.html`, `ia.html`, `ia.js`. Les anciennes sources TypeScript
  de l'extension 1.0 sont dans `apps/extension/src` à la racine du dépôt.
- `video-locale/` : Polyglot Vidéo (`polyglot_video.py`) et son lanceur `.exe` (`launcher.cs`).
- `documentation/08-EXPLOITATION-FONCTIONS.md` : mode d'emploi de chaque fonction.
- `CREDITS_LICENCES.txt` : licences (certaines sont NON COMMERCIALES).

Après un clonage : lancer `INSTALLER_POLYGLOT.vbs`, puis `moteur-local\INSTALLER_NLLB.cmd`
et `moteur-local\INSTALLER_TOUTES_LES_VOIX.cmd` (Internet nécessaire une fois).

Ne jamais ajouter `moteur-local/ia_en_ligne.json` (clés API) : il est exclu par `.gitignore`.
