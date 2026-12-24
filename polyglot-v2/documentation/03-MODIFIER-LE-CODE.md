# Modifier le code de GUELAGLOU sans se perdre

Mise à jour du 24/12/2026 (GUELAGLOU 1.25 + Vidéo + Direct, 203 langues, phases 1 à 3). Ce guide dit **quel fichier ouvrir** pour chaque besoin, puis donne des **exemples pas à pas**. Pour la liste complète des fonctions, voir [06-REFERENCE-CODE.md](06-REFERENCE-CODE.md) ; pour l'enchaînement des parties, [04-ARCHITECTURE-ET-PROTOCOLE.md](04-ARCHITECTURE-ET-PROTOCOLE.md) ; pour l'usage de chaque fonction, [08-EXPLOITATION-FONCTIONS.md](08-EXPLOITATION-FONCTIONS.md).

> Les dossiers `apps/` et `docs/` à la racine du dépôt GitHub sont **l'ancienne version** (extension en TypeScript, application Tauri). Le code de GUELAGLOU est dans `polyglot-v2/` sur GitHub, et dans `Downloads\Polyglot_Sans_Code_V14` sur le PC. Les sources TypeScript de `apps/extension/src` ne correspondent plus à l'extension actuelle : ne les recompilez pas par-dessus.

## Règles de travail (à suivre à chaque fois)

1. **Sauvegarder** les fichiers avant de les modifier : copiez-les dans un dossier `_sauvegarde_avant_<sujet>` à la racine (c'est ce qui est fait à chaque phase).
2. **Lire le bloc `# GUIDE`** en haut du fichier : il dit ce que fait le fichier, ses fonctions principales et les réglages qu'on peut changer sans risque (les noms en MAJUSCULES).
3. **Commenter** ce que vous changez, avec la date : `# 24/12/2026 : …`.
4. **Vérifier** que le fichier est toujours correct avant de relancer : dans une invite de commandes, depuis `moteur-local`, `.venv\Scripts\python.exe -m py_compile ..\video-locale\polyglot_video.py` (aucun message = pas d'erreur d'écriture).
5. **Fermer complètement** le logiciel concerné et le rouvrir (les listes et réglages sont lus au démarrage). Pour l'extension : `REDEMARRER_POLYGLOT.vbs`, puis ↻ dans `chrome://extensions`.
6. **En cas d'erreur**, lire le journal : `polyglot-video.log` (Vidéo), `polyglot-direct.log` (Direct), `moteur-local\moteur-auto.log` (moteur de l'extension), `moteur-local\installation-*.log` (installateurs).
7. **Mettre à jour** `documentation\08-EXPLOITATION-FONCTIONS.md` (fonction, fichiers, historique) puis **régénérer la référence** : double-clic sur `documentation\GENERER_REFERENCE.cmd`.
8. **Nouveau composant** (paquet, modèle, voix) : vérifier sa licence **avant** de l'ajouter, l'écrire dans `CREDITS_LICENCES.txt`, prévoir un installateur `INSTALLER_….cmd` séparé et facultatif.
9. **Envoyer sur GitHub** (voir « Commandes Git » en bas).

## Où se trouve le code ?

### Moteur local — `moteur-local\`

| Fichier | Rôle | À ouvrir pour… |
|---|---|---|
| `langues_nllb.py` | **Table unique des 203 langues** (code, code NLLB, nom affiché, code Whisper) ; ce qui marche pour chaque langue ; langues de « qualité incertaine » | Ajouter / renommer une langue, marquer une langue faible |
| `languages.py` | Listes tirées de la table : langues écoutées, détection automatique (25 langues), langues traduites par NLLB | Changer les langues de la détection automatique |
| `engine.py` | Cœur du moteur : écoute (Whisper) + choix du traducteur (Argos, NLLB, IA) | Changer quand NLLB ou Argos est utilisé |
| `african_translation.py` | Traduction NLLB-200 (et modèle baoulé) | Taille des morceaux traduits, langues collées sans espace |
| `local_translate.py` | Traducteur Argos léger (anglais, français, espagnol, chinois) | — |
| `decoupage_phrases.py`, `memoire_traductions.py` | Découpage en phrases, mémoire des phrases déjà traduites | Abréviations (« M. », « Dr. »…), taille de la mémoire |
| `reconnaissance_mms.py` | Écoute Meta MMS (dioula, bambara, wolof…) | Ajouter une langue écoutée par MMS (`CODES`) |
| `voix_genre.py` | Voix d'homme / de femme ; voix Kokoro par langue et par genre ; autres voix pour la 2e, 3e personne | Changer une voix |
| `neural_voice.py`, `voix_mms.py` | Voix Piper et MMS-TTS de l'extension | — |
| `separation_voix.py` | Séparation voix / musique (Demucs, Phase 2) | Taille des morceaux, cache |
| `locuteurs.py` | **Personnes qui parlent** (sherpa-onnx, Phase 3) | Seuil de regroupement, limite homme/femme |
| `cloud_ai.py`, `cloud_settings.py`, `configurer_ia.py` | IA en ligne facultative (clés chiffrées) | Ajouter un service IA (`PROVIDERS`) |
| `offline_guard.py` | Bloque toute sortie Internet sauf les services IA activés | — |
| `apprentissage.py`, `terminology.py`, `preferences.py` | Ce que GUELAGLOU apprend, glossaire, réglages de l'extension | Vocabulaire d'un domaine |
| `server.py` | Serveur WebSocket de l'extension (127.0.0.1:47833) | Nouveau message de l'extension |
| `capacite.py`, `resources.py`, `gpu.py` | Taille de l'ordinateur, carte NVIDIA | Seuils des petits ordinateurs |
| `installer_*.py` + `INSTALLER_*.cmd` | Installateurs facultatifs (NLLB, MMS, Kokoro, voix, Demucs, personnes…) | Nouveau modèle à télécharger |
| `verifier_langues.py` + `VERIFIER_LANGUES.cmd` | Essai réel de traduction vers chaque langue | — |

### GUELAGLOU Vidéo — `video-locale\`

| Fichier | Rôle | À ouvrir pour… |
|---|---|---|
| `polyglot_video.py` | **Programme principal** : fenêtre, lecture, `Transcriber` (écoute + traduction par tranches de 30 s), voix pendant la lecture (`VoicePlayer`), menu « ⋯ » (`more_menu`), personnes (`start_speakers`…), fermeture (`close`) | Presque tout ce qui se voit dans la fenêtre principale |
| `glou_video_ui.py` | Frise de lecture, transcription en cartes (pastilles des personnes), écran vidéo | Aspect des cartes, couleurs des personnes (`SPEAKER_COLORS`) |
| `glou_ui.py` | Composants communs : boutons, listes déroulantes avec recherche (`Dropdown`, `Select`), fenêtres de message, saisie (`ask_text`) | Comportement d'une liste ou d'un bouton |
| `glou_theme.py`, `glou_apparence.py` | Palettes, mode sombre / clair, fenêtre Apparence | Ajouter une palette |
| `centre_export.py` | Fenêtre « Exporter ma vidéo » (destinations, formats, aperçu) | Ajouter un choix dans l'export |
| `moteur_export.py` | Fabrication des fichiers exportés (vidéo, son, sous-titres, TXT/DOCX/PDF/XLSX…) | Format d'un fichier exporté |
| `export_video.py`, `rendu_format.py` | Styles de sous-titres incrustés, cadrage | Style de sous-titres par défaut (`STYLES`) |
| `doublage.py` | Voix traduite enregistrée dans la vidéo, une voix par personne (`SpeakerVoices`) | Vitesse maximale (`MAX_SPEED`), volumes (`DUCK`, `ENSEMBLE`) |
| `lien_video.py`, `source_lien.py`, `doublage_site.py` | Lire une vidéo à partir d'un lien (yt-dlp), sous-titres et doublages du site | — |
| `sous_titres_video.py` | Sous-titres déjà présents dans la vidéo (lecture d'image) | — |
| `mes_travaux.py` | « Mes travaux » | — |

### GUELAGLOU Direct — `direct-locale\polyglot_direct.py`
Capture du son (PC, micro), découpage, Whisper, traduction, fenêtre flottante. Listes de langues avec recherche : classe `LanguageBox`.

### Extension Chrome — `extension\`
- **Lisibles, à modifier** : `popup.html` (panneau, listes de langues), `ia.html` / `ia.js` (page IA en ligne), `glou-theme.js` / `glou-theme.css` (palettes), `langues-recherche.js` (recherche dans les listes), `manifest.json`.
- **Minifiés, à ne pas modifier** : `popup.js`, `background.js`, `offscreen.js`, `content.js`, `page.js`, `chunks\*.js`. Leur source lisible n'existe plus. Pour ajouter un comportement, faire comme `langues-recherche.js` : un **petit fichier séparé**, chargé par `popup.html`.

### Fichiers de réglages (racine du dossier, créés tout seuls)
`glou_video_prefs.json` (langues, volume, disposition, réglage « personnes »…), `glou_voix.json` (voix d'homme / de femme), `glou_theme.json` et `glou_themes_perso.json` (apparence), `glou_travaux.json` (Mes travaux), `glou_export.json` et `glou_encodeurs.json` (exports). Les effacer remet les réglages par défaut. **À côté de chaque vidéo** : `<vidéo>.polyglot.json` (traduction déjà faite) et `<vidéo>.locuteurs.json` (personnes qui parlent).

## Exemples pas à pas

### 1. Ajouter une langue
1. Ouvrir `moteur-local\langues_nllb.py`, liste `LANGUES`.
2. Ajouter une ligne `("code", "jeton_NLLB", "Nom affiché", "code_whisper" ou None)`. Le jeton NLLB doit exister dans la liste FLORES-200 ; le code GUELAGLOU est en minuscules (2 ou 3 lettres, variante après un tiret : `zh-hant`).
3. Lancer `moteur-local\VERIFIER_LANGUES.cmd` : la nouvelle langue doit être « OK ».
4. Extension : ajouter `<option value="code">Nom</option>` dans les deux listes de `extension\popup.html` (avec « 🎤 » si Whisper l'écoute).
5. Si la traduction est faible, ajouter le code à `QUALITE_INCERTAINE`.
6. Rien d'autre : GUELAGLOU Vidéo, Direct et le moteur lisent la table au démarrage.

### 2. Faire écouter une nouvelle langue par Meta MMS
1. Vérifier que la langue existe dans MMS (code ISO 639-3, liste du modèle `facebook/mms-1b-all`).
2. Ajouter `"code_guelaglou": ["code_mms"]` dans `CODES` de `moteur-local\reconnaissance_mms.py`, et le code dans `MMS_SOURCES` de `video-locale\polyglot_video.py`.
3. Relancer `moteur-local\INSTALLER_MMS.cmd` (il télécharge l'adaptateur de la langue).

### 3. Changer une voix ou en ajouter une pour une 2e personne
- Voix Kokoro d'une langue : `KOKORO` dans `moteur-local\voix_genre.py`, par genre (`{"femme": "af_heart", "homme": "am_michael"}`). Noms possibles : voir le fichier `models\kokoro\voices-v1.0.bin`.
- Voix des personnes suivantes du même genre : `KOKORO_AUTRES` (même fichier).
- Voix Piper : remplacer `models\voices\<code>.onnx` et `.onnx.json` ; voix de l'autre genre : `<code>-homme.onnx` ou `<code>-femme.onnx` (voir `installer_voix_homme_femme.py`).

### 4. Régler la reconnaissance des personnes
Dans `moteur-local\locuteurs.py` :
- trop de personnes trouvées (une même voix coupée en deux) → augmenter `THRESHOLD` (ex. 0.6) ;
- pas assez (deux voix confondues) → le baisser (ex. 0.4) ;
- genre mal deviné → ajuster `PITCH_LIMIT` (en Hz ; 165 par défaut).
Puis, dans GUELAGLOU Vidéo : menu « ⋯ » → « Distinguer les personnes » → « Refaire la recherche pour cette vidéo ».

### 5. Ajouter un réglage dans le menu « ⋯ » de GUELAGLOU Vidéo
1. Dans `polyglot_video.py`, fonction `more_menu` : ajouter une ligne `options.append(("cle", "Texte affiché", "icone"))`. Les icônes existantes sont listées dans `glou_ui.py` (dictionnaire des icônes : `mic`, `music`, `edit`, `plus`, `refresh`, `clock`…).
2. Dans la fonction `chosen` juste en dessous : `elif value == "cle": …`.
3. Garder la valeur dans `self.prefs["ma_cle"] = …` puis `self.save_video_prefs()` : elle est enregistrée dans `glou_video_prefs.json` et relue au démarrage (`self.prefs.get("ma_cle", valeur_par_defaut)`).
Exemple complet à copier : `speakers_menu` (réglage « Distinguer les personnes »).

### 6. Changer un style de sous-titres ou un format d'export
- Styles incrustés : `STYLES` dans `video-locale\export_video.py`.
- Contenu d'un fichier exporté (TXT, DOCX, PDF…) : `write_transcript` dans `video-locale\moteur_export.py` ; sous-titres SRT, VTT, ASS, SSA : `write_subtitles`.

### 7. Changer quel traducteur est utilisé
`translate_text` et `translate_sentence` dans `moteur-local\engine.py` ; paires où NLLB remplace Argos : `NLLB_PREFERRED` dans `languages.py`.

### 8. Ajouter un composant (paquet ou modèle)
1. Vérifier la licence (pas de GPL, AGPL ou « non commercial » sans accord) et la soumettre avant tout ajout.
2. Écrire `moteur-local\installer_<nom>.py` sur le modèle de `installer_locuteurs.py` : installation pip, téléchargement en fichier `.part` puis renommage, essai à la fin, résultat dans `installation-<nom>.log`.
3. Écrire `INSTALLER_<NOM>.cmd` (3 lignes, voir `INSTALLER_LOCUTEURS.cmd`).
4. Dans le code qui l'utilise, une fonction `installed()` et un message clair qui dit quel `.cmd` lancer quand il manque.
5. Ajouter le composant et sa licence dans `CREDITS_LICENCES.txt`.

## Commandes Git (envoyer sur GitHub)

Le dépôt est `juniorbaklers/polyglot-live-translator`, branche `polyglot-v2-moteur-local`, dossier `polyglot-v2`. Le dossier du PC (`Polyglot_Sans_Code_V14`) n'est pas lui-même un dépôt Git : on copie les fichiers modifiés dans une copie du dépôt, puis :

```text
git checkout polyglot-v2-moteur-local
git pull
(copier les fichiers modifiés dans polyglot-v2\…)
git add -A
git commit -m "Ce qui a changé, en une phrase"
git push
```

Ne jamais envoyer : `ia_en_ligne.json` (clés API), les dossiers `models`, `.venv`, les journaux `.log`, les fichiers `*.polyglot.json` et `*.locuteurs.json` (ils sont déjà exclus par `.gitignore`).
