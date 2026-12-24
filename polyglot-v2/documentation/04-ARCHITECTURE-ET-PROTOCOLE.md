# Architecture de GUELAGLOU et protocole de l'extension

Mise à jour du 24/12/2026. Ce document explique **comment les parties de GUELAGLOU s'enchaînent** : qui appelle qui, où passent le son et le texte, où sont gardées les données. Pour savoir quel fichier modifier : [03-MODIFIER-LE-CODE.md](03-MODIFIER-LE-CODE.md). Pour chaque fonction : [06-REFERENCE-CODE.md](06-REFERENCE-CODE.md).

## 1. Vue d'ensemble

GUELAGLOU, ce sont **trois programmes qui partagent un même moteur** (le dossier `moteur-local`) :

```text
                         ┌──────────────────────────────────────────────┐
                         │                 moteur-local                  │
                         │  langues_nllb.py ─► languages.py              │
                         │  engine.py  (écoute Whisper + choix du        │
                         │              traducteur Argos / NLLB / IA)    │
                         │  african_translation.py (NLLB-200)            │
                         │  reconnaissance_mms.py  (écoute Meta MMS)     │
                         │  voix_genre.py, neural_voice.py, voix_mms.py  │
                         │  separation_voix.py (Demucs)                  │
                         │  locuteurs.py (personnes, sherpa-onnx)        │
                         │  cloud_ai.py (IA en ligne, facultative)       │
                         └──────▲─────────────▲──────────────▲──────────┘
                                │ import      │ import       │ import
                                │ (même       │ (même        │
                                │ programme)  │ programme)   │
   ┌────────────────────────────┴──┐  ┌───────┴────────┐  ┌──┴───────────────────┐
   │ GUELAGLOU Vidéo                │  │ GUELAGLOU      │  │ server.py            │
   │ video-locale/polyglot_video.py │  │ Direct         │  │ ws://127.0.0.1:47833 │
   │ (lecteur, transcription,       │  │ direct-locale/ │  │ (lancé par           │
   │  doublage, exports)            │  │ polyglot_      │  │  DEMARRER_POLYGLOT)  │
   └────────────────────────────────┘  │ direct.py      │  └──▲───────────────────┘
                                       └────────────────┘     │ WebSocket (JSON)
                                                          ┌───┴──────────────────┐
                                                          │ Extension Chrome      │
                                                          │ extension/            │
                                                          └───────────────────────┘
```

- **GUELAGLOU Vidéo** et **GUELAGLOU Direct** chargent le moteur **dans leur propre programme** (`sys.path` pointe vers `moteur-local`) : pas de serveur, pas de réseau.
- **L'extension Chrome** ne peut pas charger du Python : elle parle au moteur par le **serveur local** `server.py`, sur `127.0.0.1:47833` uniquement (jamais visible depuis un autre ordinateur).
- Tout fonctionne **hors ligne**. Internet ne sert qu'aux installateurs (une fois), aux vidéos lues à partir d'un lien, et à l'IA en ligne si elle est activée. `offline_guard.py` bloque toute autre connexion.

## 2. Les langues : une seule table

```text
langues_nllb.py (203 langues : code, jeton NLLB, nom, code Whisper)
   ├─► languages.py ............ listes du moteur (écoute, détection auto, NLLB)
   ├─► african_translation.TOKENS  code GUELAGLOU → jeton NLLB
   ├─► polyglot_video.py ....... TARGETS / SOURCES / LANG_NAMES (et Direct, qui les reprend)
   ├─► resume_capacites() ...... indication grise des listes : texte · écoute · voix · qualité
   └─► verifier_langues.py ..... essai réel de chaque langue
extension/popup.html : listes recopiées une fois (fichier HTML, pas de Python dans Chrome)
```

## 3. GUELAGLOU Vidéo : le trajet d'une vidéo

```text
Ouvrir une vidéo (App.open)
 ├─ AudioPlayer ........ lit le son (fichier WAV temporaire, lecteur Windows MCI)
 ├─ VideoDecoder ....... images décodées en avance (PyAV)
 ├─ load_cache ......... relit <vidéo>.polyglot.json si la traduction existe déjà
 ├─ start_transcriber .. fil « Transcriber » :
 │     son par tranches de 30 s, en partant de l'endroit regardé
 │     → écoute : Whisper (faster-whisper), Meta MMS (langues africaines) ou IA en ligne
 │       (mode chant : grand modèle, voix isolée par Demucs si activé)
 │     → phrases → engine.translate_* (Argos / NLLB-200 / IA en ligne)
 │     → événements « item » dans une file → App.poll → App.add_item
 ├─ start_scout ........ sous-titres déjà présents (fichier, piste, image, site)
 └─ start_speakers ..... fil « personnes » (Phase 3) : tout le son à 16 kHz
       → locuteurs.diarize (qui parle quand) + guess_genre (homme / femme)
       → <vidéo>.locuteurs.json → mark_speakers sur chaque phrase

Chaque phrase (item) est un dictionnaire :
  start, end, original, translation, cible, modifie,
  locuteur, locuteur_nom, locuteur_genre, locuteur_main   (Phase 3)

Phrases → transcription en cartes (glou_video_ui.TranscriptList)
       → sous-titres sur l'image
       → voix pendant la lecture (VoicePlayer : Piper, MMS ou voix Windows, genre de la personne)
       → <vidéo>.polyglot.json (toutes les 15 s et à la fermeture)
       → exports (centre_export → moteur_export) : vidéo, son doublé (doublage.build_track,
         une voix par personne), sous-titres, transcription
```

Règle importante : **les fils en arrière-plan ne touchent jamais la fenêtre**. Ils déposent leurs résultats dans des files (`events`, `ui_events`, `speaker_events`), que `App.poll` lit toutes les 150 ms dans le fil de la fenêtre. Tkinter ne supporte pas d'être appelé depuis un autre fil.

## 4. GUELAGLOU Direct

```text
Son du PC (capture « loopback » WASAPI) et/ou micro (soundcard)
 → AudioService → Listener : détection de voix Silero, phrases de 0,55 s de silence ou 7 s au plus
 → Whisper (carte NVIDIA si possible) → engine.translate_passage
 → fenêtre flottante (Overlay, mêmes styles que les sous-titres de la vidéo)
 → à l'arrêt : transcription .txt et .docx avec l'heure de chaque phrase
```

## 5. Extension Chrome et protocole du serveur local

L'extension capture le son de l'onglet (`offscreen`), lit les sous-titres du lecteur (`content`), traduit le texte des pages (`page`) et affiche la fenêtre de traduction. Le moteur s'identifie comme `polyglot-local-free-v12`.

**Association** : l'extension envoie `pair.request` avec son identifiant, vérifié contre l'en-tête `Origin: chrome-extension://…` ; le serveur répond par un jeton temporaire, joint ensuite à chaque commande. Un seul client associé à la fois. Cela empêche une page web ordinaire d'utiliser le moteur ; ce n'est pas une protection contre un programme malveillant installé sur le PC.

| Sens | Message | Rôle |
|---|---|---|
| Extension → moteur | `health.request` | Vérifier le moteur, sans jeton ni session |
| Moteur → extension | `health.result` | Identifiant, version, prêt / occupé, langues installées |
| Extension → moteur | `pair.request` | Demande d'association |
| Moteur → extension | `pair.accepted` / `pair.rejected` | Jeton, ou raison du refus |
| Extension → moteur | `session.start` | Langues (codes de `langues_nllb.py`), mode (`audio`, `captions`, `page`), réglages |
| Extension → moteur | `audio.chunk` | Morceau de son (WebM en base64, 2 Mo au plus) |
| Moteur → extension | `audio.ack` | Accusé de réception, temps de traitement |
| Extension → moteur | `text.chunk` / `text.flush` | Sous-titres du lecteur (texte ≤ 4000 caractères, avec temps) |
| Extension → moteur | `page.chunk` | Texte d'une page web à traduire |
| Moteur → extension | `page.result` | Traduction du texte de la page |
| Moteur → extension | `subtitle` | Phrase originale et traduite, révision, finale ou non, temps |
| Extension → moteur | `voice.synthesize` | Lire une phrase (Piper / MMS) |
| Moteur → extension | `voice.result` | Son WAV en base64, ou erreur |
| Extension → moteur | `session.reading` | Traduire ou non les brouillons |
| Extension → moteur | `session.stop` | Fin de la session |
| Moteur → extension | `state`, `notice`, `error` | Chargement, avis, erreur lisible |
| Page IA → moteur | `cloud.*` → `cloud.result` | Réglages de l'IA en ligne (`cloud_settings.py`) |

Langue source sans écoute Whisper (dioula, baoulé, wolof, ou une des langues « texte seulement ») : le serveur refuse le mode `audio` avec un message qui conseille les sous-titres du lecteur ou la traduction de la page.

## 6. Où sont les données

| Donnée | Emplacement |
|---|---|
| Modèles (Whisper, NLLB, MMS, Kokoro, Piper, Demucs, personnes) | `moteur-local\models\` (téléchargés par les `INSTALLER_*.cmd`, jamais sur GitHub) |
| Traduction d'une vidéo | `<vidéo>.polyglot.json` à côté de la vidéo |
| Personnes d'une vidéo (tours de parole, noms, genres) | `<vidéo>.locuteurs.json` à côté de la vidéo |
| Vidéo lue à partir d'un lien | `%LOCALAPPDATA%\GUELAGLOU\liens\<titre>.lien` (+ sa traduction) ; flux temporaire dans `%TEMP%\GUELAGLOU-liens`, effacé à la fermeture |
| Sous-titres de sites gardés 7 jours | `%LOCALAPPDATA%\GUELAGLOU\sous_titres_site` |
| Réglages | `glou_*.json` à la racine du dossier (voir 03) |
| Mémoire des traductions, apprentissage | `moteur-local\memoire_traductions.sqlite3`, `apprentissage.sqlite3` |
| Clés de l'IA en ligne | `moteur-local\ia_en_ligne.json`, chiffrées pour le compte Windows (DPAPI) — jamais à publier |
| Réglages de l'extension | `chrome.storage` (dans Chrome) |
| Journaux | `polyglot-video.log`, `polyglot-direct.log`, `moteur-local\moteur-auto.log`, `moteur-local\installation-*.log` |

## 7. Accès à l'IA en ligne pour les testeurs

Les testeurs n'ont pas de clé API. Quand l'administrateur leur donne un code d'accès, leurs demandes passent par un **relais** (dossier `relais-supabase` sur GitHub, projet Supabase « guelaglou ») qui garde la clé, coupe un accès, limite l'usage par jour et note la consommation. Sans code, GUELAGLOU reste 100 % local.

## 8. Ce qui ne fait plus partie de GUELAGLOU

À la racine du dépôt GitHub, `apps/` (extension TypeScript 1.25, application Tauri avec React et Rust), `packages/`, `docs/` et `release/` sont l'**ancienne version**. Elle n'est plus utilisée et ses sources ne correspondent plus à l'extension actuelle (dont les fichiers `popup.js`, `background.js`… sont minifiés). Le code actif est uniquement dans `polyglot-v2/`.
