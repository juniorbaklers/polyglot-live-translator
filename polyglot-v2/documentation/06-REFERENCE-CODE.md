# Référence du code — GUELAGLOU (fabriquée automatiquement)

Générée le 26/12/2026 à 12:42 par `documentation\generer_reference.py` (double-clic sur `documentation\GENERER_REFERENCE.cmd`). **Ne modifiez pas ce fichier à la main** : il est entièrement refait à chaque génération. Pour changer une description, changez le commentaire dans le code, puis régénérez.

**87 fichiers, 1284 fonctions et méthodes.** Pour chaque fichier : son bloc « GUIDE » (rôle, fonctions, réglages), ses réglages en MAJUSCULES, puis chaque classe et fonction avec son numéro de ligne (pour la retrouver dans VS Code : Ctrl+G puis le numéro).

Pour savoir **quel fichier toucher** selon ce que vous voulez faire, ouvrez d'abord [03-MODIFIER-LE-CODE.md](03-MODIFIER-LE-CODE.md) ; pour **comment les parties s'enchaînent**, [04-ARCHITECTURE-ET-PROTOCOLE.md](04-ARCHITECTURE-ET-PROTOCOLE.md).

## Sommaire

- [Moteur local (traduction, reconnaissance, voix, serveur de l'extension)](#moteur-local) — 55 fichiers
- [GUELAGLOU Vidéo (lecteur, transcription, doublage, exports)](#video-locale) — 17 fichiers
- [GUELAGLOU Direct (traduction en direct des réunions)](#direct-locale) — 2 fichiers
- [Installation et installateur des testeurs](#installation) — 3 fichiers
- [Extension Chrome](#extension)

## moteur-local

Moteur local (traduction, reconnaissance, voix, serveur de l'extension).

### `moteur-local/african_translation.py`

```text
GUIDE -- traduction par NLLB-200 (et modeles africains specialises).
 - TOKENS        : code GUELAGLOU -> code NLLB (ex. 'wol' -> 'wol_Latn'), lu dans langues_nllb.py (202 langues).
 - AfricanTranslator.available(name) : le modele est-il installe et la RAM suffisante (0,9 Gio) ?
 - NllbFirst     : essaie NLLB, et repasse a l'ancien traducteur (Argos) en cas d'echec.
 Modele : models/african/nllb (installer_nllb.py). Licence CC-BY-NC-4.0.
```

*Traduction locale expérimentale, sans téléchargement durant la capture.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `translation_route(source, target)` | 25 | Détermine les étapes Argos et NLLB, avec pivot français lorsque nécessaire pour le baoulé. |
| **classe** | **AfricanTranslator** | 36 | — |
| méthode | `AfricanTranslator.__init__(self, root)` | 37 | — |
| méthode | `AfricanTranslator.available(self, name)` | 43 | Le modele est-il installe ? (sans le charger) |
| méthode | `AfricanTranslator.require_pair(self, source, target)` | 48 | Vérifie les modèles africains requis par une route avant d’accepter la session. |
| méthode | `AfricanTranslator.load(self, name)` | 60 | Charge un modèle africain CTranslate2 local après le contrôle de mémoire disponible. |
| méthode | `AfricanTranslator.direct(self, text, name, source, target)` | 81 | Tokenise un passage, traduit avec le modèle africain indiqué et décode sa sortie dans la langue cible. |
| méthode | `AfricanTranslator.translate(self, text, source, target, classic)` | 110 | Exécute la route de traduction africaine complète, avec le traducteur classique fourni pour les étapes Argos. |
| **classe** | **NllbFirst** | 118 | Phrases finales des paires frequentes : NLLB-200, et l'ancien moteur en secours. |
| méthode | `NllbFirst.__init__(self, manager, source, target, fallback)` | 120 | — |
| méthode | `NllbFirst.hypotheses(self, text, num_hypotheses=1)` | 123 | — |
| **classe** | **AfricanTranslation** | 132 | — |
| méthode | `AfricanTranslation.__init__(self, manager, source, target, classic)` | 133 | — |
| méthode | `AfricanTranslation.hypotheses(self, text, num_hypotheses=1)` | 136 | — |

### `moteur-local/ai_experts.py`

*Experts de traduction originaux, servis exclusivement par Ollama local.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `local_request(path, payload=None, timeout=8)` | 17 | Effectue une requête HTTP bornée vers Ollama sur localhost uniquement. |
| fonction | `choose_installed_model(models, available)` | 37 | Choisit un modèle Ollama déjà présent et adapté à la mémoire disponible, sans téléchargement. |
| **classe** | **LocalExpert** | 49 | — |
| méthode | `LocalExpert.__init__(self, preferences)` | 50 | — |
| méthode | `LocalExpert.translate(self, text, source, target, domain, terms, history)` | 57 | Applique l’expert Ollama au texte avec domaine, glossaire et contexte ; refuse les sorties invalides et retourne None pour le repli classique. |

### `moteur-local/anti_repetition.py`

```text
GUIDE -- filtres contre les boucles de Whisper (meme phrase repetee sur la musique)
et contre le bruit transcrit en texte. Les seuils sont dans chaque fonction.
```

*Supprime les boucles de repetition que Whisper produit sur la musique ou le silence.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_key(text)` | 9 | — |
| fonction | `collapse_repetitions(text)` | 13 | Renvoie (texte nettoye, True si une boucle a ete retiree). |
| fonction | `suspicious_segment(segment)` | 46 | Passage tres probablement invente (bruit, musique, silence). |
| fonction | `noise_text(text)` | 59 | Texte que Whisper invente souvent sur une musique sans paroles. |
| fonction | `loudness(samples)` | 68 | Niveau sonore moyen d'un extrait (0 = silence). |

### `moteur-local/apprentissage.py`

```text
GUIDE -- ce que GUELAGLOU apprend des videos sous-titrees et de vos corrections.
 - Fichier : moteur-local/apprentissage.sqlite3 (reste sur ce PC, jamais envoye).
 - paires      : phrase reconnue (langue parlee) -> bonne traduction (sous-titres de la video, piste,
                 fichier .srt, ou correction faite a la main). Reprise telle quelle, ou si une phrase
                 est tres proche (similarite >= SEUIL), la fois suivante.
 - vocabulaire : noms propres et mots rares vus dans de vraies transcriptions -> donnes a Whisper
                 (« hotwords ») pour qu'il les reconnaisse mieux.
 - corpus()    : exporte toutes les paires (TSV / JSONL) pour un futur reentrainement des modeles.
 - Les modeles d'IA eux-memes (Whisper, NLLB) ne sont pas modifies : c'est une memoire qui s'enrichit.
Licence : SQLite (domaine public), difflib (bibliotheque standard de Python).
```

*Memoire d'apprentissage de GUELAGLOU : paires de traduction et vocabulaire.*

Réglages : `SEUIL` (l. 21) — similarite minimale pour reprendre une phrase « presque identique »

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `propre(texte)` | 36 | Retire les caracteres invisibles et les tirets de dialogue des sous-titres (« - Bonjour »). |
| fonction | `normaliser(texte)` | 43 | — |
| **classe** | **Apprentissage** | 47 | — |
| méthode | `Apprentissage.__init__(self, fichier=FICHIER)` | 48 | — |
| méthode | `Apprentissage._ouvrir(self)` | 54 | — |
| méthode | `Apprentissage.apprendre(self, paires, source, cible, origine='video', video='')` | 66 | paires = [(phrase reconnue, bonne traduction)]. Une correction manuelle remplace toujours l'ancienne. |
| méthode | `Apprentissage.apprendre_vocabulaire(self, textes, langue)` | 90 | Noms propres et mots rares (majuscule au milieu d'une phrase, trait d'union, chiffres). |
| méthode | `Apprentissage._paires(self, source, cible)` | 108 | ---- utiliser |
| méthode | `Apprentissage.chercher(self, texte, source, cible)` | 116 | Traduction apprise pour cette phrase (identique ou tres proche), sinon None. |
| méthode | `Apprentissage.mots_cles(self, langue, nombre=40)` | 134 | Vocabulaire appris a donner a Whisper (les plus frequents). |
| méthode | `Apprentissage.statistiques(self)` | 144 | — |
| méthode | `Apprentissage.corpus(self, chemin)` | 151 | Exporte toutes les paires apprises (.tsv ou .jsonl) pour un futur reentrainement. |
| fonction | `memoire()` | 169 | — |

### `moteur-local/auto_start.py`

*Installation facultative d'un raccourci dans le Démarrage de l'utilisateur.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `ps_quote(value)` | 10 | Protège une valeur littérale dans une commande PowerShell, y compris les apostrophes du chemin. |
| fonction | `create_shortcut(link, pythonw, root, precision=False, light=False)` | 15 | Crée un raccourci Windows vers le lanceur local, avec chemins correctement protégés et options de profil. |
| fonction | `shortcut_path()` | 29 | Retourne l’emplacement du raccourci Polyglot dans le démarrage du compte Windows courant. |
| fonction | `install(precision=False)` | 34 | Active le démarrage du moteur pour le compte Windows en utilisant l’environnement réellement installé. |
| fonction | `main()` | 53 | — |

### `moteur-local/benchmark.py`

*Mesure locale de reconnaissance ; jamais une note de qualité de traduction.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `word_error_rate(reference, actual)` | 11 | Calcule le taux d’erreur de mots d’une transcription contre une référence humaine. |
| fonction | `main()` | 26 | — |

### `moteur-local/capacite.py`

```text
GUIDE -- capacite de l'ordinateur : GUELAGLOU s'adapte tout seul aux petits ordinateurs.
 - mesurer()  : memoire vive (totale / libre), coeurs, carte NVIDIA utilisable (CUDA) ; resultat garde en memoire.
 - niveau     : « puissant » (carte NVIDIA + 12 Go), « modeste » (moins de 6 Go ou moins de 4 coeurs), sinon « moyen ».
Ce que GUELAGLOU en fait :
 - modeste  : reconnaissance « Rapide » proposee au premier lancement, export « Standard » conseille,
              Meta MMS compresse en int8 (environ 1,3 Go de memoire au lieu de 4 Go) ;
 - sans carte NVIDIA : tout marche sur le processeur (plus lentement) ; l'export choisit l'encodeur du processeur.
Mesure legere : n'importe pas torch (lent a charger).
```

*Mesure de la capacite de l'ordinateur pour adapter les reglages de GUELAGLOU.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `cuda()` | 16 | Vrai si une carte NVIDIA est utilisable (pilote CUDA present). |
| fonction | `mesurer(refresh=False)` | 25 | — |
| fonction | `ram_libre()` | 48 | — |
| fonction | `description()` | 56 | — |

### `moteur-local/caption_buffer.py`

*Regroupe les pistes fragmentées sans attendre pour afficher la première proposition.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **CaptionBuffer** | 6 | — |
| méthode | `CaptionBuffer.__init__(self, translate, translate_final=None, reset_context=None, translate_drafts=True)` | 7 | — |
| méthode | `CaptionBuffer.result(self, final, bounded=False)` | 15 | Construit une mise à jour de sous-titre avec identifiant, révision, état final, langues et repères temporels. |
| méthode | `CaptionBuffer.finish(self)` | 31 | Finalise le dernier passage en attente lors de l’arrêt, sans inventer de texte absent. |
| méthode | `CaptionBuffer.flush_expired(self, position)` | 39 | Finalise une phrase de sous-titres après le délai de pause observé dans le lecteur vidéo. |
| méthode | `CaptionBuffer.process(self, text, language, target, start, end)` | 46 | Assemble les révisions de sous-titres accessibles avec leurs temps et finalise les phrases aux frontières reconnues. |

### `moteur-local/chatterbox_travail.py`

```text
GUIDE -- programme separe de Chatterbox (Phase 4 bis, 26/12/2026). Il tourne avec l'environnement Python a part
 moteur-local\.venv-chatterbox (torch 2.6, transformers 5.2...), jamais dans GUELAGLOU lui-meme.
 Usage : <.venv-chatterbox>\Scripts\python.exe chatterbox_travail.py <travail.json>
  travail.json = {"phrases": [{"texte", "langue", "reference" (WAV de la voix d'origine), "duree_max", "sortie"}]}
 Pour chaque phrase : Chatterbox Multilingual la dit avec la voix de la reference, la ralentit ou l'accelere pour
 tenir dans duree_max (jusqu'a 1,3 fois plus vite, sans changer la hauteur de la voix), puis l'ecrit en WAV 16 bits.
 Avancement sur la sortie standard (« AVANCEMENT 0.42 ») ; journal dans polyglot-chatterbox.log (racine du dossier).
 Modele : moteur-local\models\chatterbox (HF_HOME). Filigrane PerTh (MIT) ajoute par Chatterbox lui-meme.
```

*Programme separe : fait dire une liste de phrases par Chatterbox Multilingual.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `log(message)` | 24 | — |
| fonction | `write_wav(path, audio, rate)` | 32 | — |
| fonction | `load_model()` | 42 | — |
| fonction | `main(job_path)` | 49 | — |

### `moteur-local/chatterbox_voix.py`

```text
GUIDE -- Phase 4 bis (26/12/2026) : voix d'origine avec CHATTERBOX MULTILINGUAL (Resemble AI, licence MIT), en option.
 Plus naturel qu'OpenVoice : Chatterbox fabrique directement la phrase traduite avec la voix de la personne (il
 ecoute un echantillon de 10 a 15 s de sa voix). Seulement avec une carte NVIDIA, et pour 22 langues (CHATTERBOX_LANGS ;
 le japonais est exclu car son paquet de prononciation, pykakasi, est sous licence GPL). Ailleurs, OpenVoice reste utilise.
 Organisation :
  - Chatterbox exige torch 2.6, transformers 5.2 et numpy < 2 : il vit dans son PROPRE environnement Python
    (moteur-local\.venv-chatterbox) pour ne rien casser du moteur. GUELAGLOU le lance comme programme separe
    (chatterbox_travail.py) avec la liste des phrases a dire ; le programme rend un fichier WAV par phrase.
  - Modele telecharge dans moteur-local\models\chatterbox (HF_HOME), environ 3 Go avec torch a part.
 Installation : moteur-local\INSTALLER_CHATTERBOX.cmd (installer_chatterbox.py).
 Fonctions :
  - installed() / cuda()         : environnement et modele installes ? carte NVIDIA vue par l'installateur ?
  - usable(language)             : Chatterbox utilisable pour cette langue sur ce PC (installe + NVIDIA + langue).
  - synthesize(phrases, dossier, progress, cancel) : fait dire toutes les phrases d'un coup (le modele n'est charge
                                   qu'une fois). phrases = [{"texte", "langue", "reference" (WAV), "duree_max"}].
                                   Renvoie une liste de (echantillons float32, frequence) dans le meme ordre.
 Chaque son produit par Chatterbox porte le filigrane inaudible PerTh de Resemble AI (MIT).
```

*Voix d'origine avec Chatterbox Multilingual, dans un environnement Python separe.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_info()` | 39 | — |
| fonction | `installed()` | 46 | — |
| fonction | `cuda()` | 50 | — |
| fonction | `usable(language)` | 54 | — |
| fonction | `_read_wav(path)` | 58 | — |
| fonction | `synthesize(phrases, folder, progress=None, cancel=None)` | 67 | Toutes les phrases d'un coup dans le programme separe. Leve RuntimeError avec la fin du journal en cas d'echec. |

### `moteur-local/cloud_ai.py`

```text
GUIDE -- IA en ligne facultative (Claude, OpenAI, Gemini, Groq, Mistral, DeepSeek, OpenRouter...).
 - PROVIDERS / SPEECH_PROVIDERS : adresses et modeles par defaut de chaque service. Ajouter un service ici.
 - Les cles API sont chiffrees avec Windows DPAPI (seal/unseal) dans ia_en_ligne.json, JAMAIS envoyees
   a l'extension (seulement 'ab...cd'). Ce fichier ne doit jamais etre publie (voir .gitignore).
 - translate_batch() : traduit plusieurs lignes ensemble (JSON numerote) pour garder les liens.
 - CloudSpeech       : reconnaissance vocale en ligne (format Whisper API, mots horodates).
 - allowed_hosts()   : seules ces adresses sont autorisees par offline_guard.py.
```

*IA en ligne facultative pour Polyglot (desactivee par defaut).*

Réglages : `NO_TEMPERATURE` (l. 64) — certains modeles de raisonnement refusent ce reglage

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **CloudError** | 75 | — |
| fonction | `_dpapi(data, protect)` | 81 | — |
| fonction | `seal(secret)` | 100 | — |
| fonction | `unseal(value)` | 108 | — |
| fonction | `default_config()` | 120 | — |
| fonction | `load_config()` | 129 | Configuration avec les cles dechiffrees. Relue seulement si le fichier change. |
| fonction | `save_config(config)` | 149 | — |
| fonction | `remembered_admin_password()` | 163 | — |
| fonction | `remember_admin_password(password)` | 170 | Garde (ou oublie si vide) le mot de passe administrateur sur ce PC, chiffre pour le compte Windows. |
| fonction | `uses_relay(part)` | 184 | — |
| fonction | `relay_status(code, timeout=15)` | 188 | Etat d'un code d'acces (nom, expiration, limites, usage du jour, services actives par l'administrateur). |
| fonction | `relay_admin(password, action, timeout=30, **data)` | 193 | Appel d'administration du relais (mot de passe administrateur verifie par le serveur). |
| fonction | `translation_enabled(config=None)` | 200 | — |
| fonction | `speech_enabled(config=None)` | 205 | — |
| fonction | `allowed_hosts(config=None)` | 210 | Adresses Internet que le moteur a le droit de joindre (uniquement les services actives). |
| fonction | `describe(config=None)` | 222 | — |
| fonction | `_friendly(code, detail)` | 240 | — |
| fonction | `_request(url, body=None, headers=None, timeout=20)` | 258 | — |
| fonction | `_headers(kind, key, json_body=True)` | 288 | — |
| fonction | `list_models(part, kind=None)` | 297 | Modeles proposes par le service, pour choisir sans deviner leur nom. |
| fonction | `pick_text_model(names)` | 315 | Choisit un modele rapide et economique pour la traduction en direct. |
| fonction | `pick_speech_model(names)` | 325 | — |
| fonction | `translate(text, source, target, domain='general', terms=(), history=(), config=None, timeout=12)` | 343 | — |
| fonction | `translate_batch(lines, source, target, context=(), config=None, timeout=40)` | 392 | Traduit plusieurs lignes qui se suivent en une seule demande, pour garder la logique d'ensemble. |
| **classe** | **CloudExpert** | 437 | Meme interface que l'expert Ollama du moteur : renvoie None pour revenir au moteur local. |
| méthode | `CloudExpert.__init__(self)` | 440 | — |
| méthode | `CloudExpert.translate(self, text, source, target, domain, terms, history)` | 445 | — |
| fonction | `wav_bytes(audio, rate=16000)` | 464 | — |
| fonction | `_multipart(fields, file_bytes)` | 476 | — |
| fonction | `_language_code(value)` | 487 | — |
| **classe** | **CloudSpeech** | 492 | Reconnaissance vocale en ligne avec la meme forme de resultat que faster-whisper. |
| méthode | `CloudSpeech.__init__(self, config=None)` | 495 | — |
| méthode | `CloudSpeech.transcribe(self, audio, language=None, initial_prompt=None, timeout=20, **ignored)` | 498 | — |
| fonction | `test_translation(part)` | 542 | — |
| fonction | `test_speech(part)` | 549 | — |

### `moteur-local/cloud_settings.py`

```text
GUIDE -- reponses aux messages 'cloud.*' de la page extension/ia.html (lire, enregistrer, tester).
server.py n'accepte ces messages que si l'origine est l'extension Polyglot.
```

*Reglages de l'IA en ligne demandes par la page « IA en ligne » de l'extension Chrome.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_presets(table)` | 17 | — |
| fonction | `public_config()` | 22 | — |
| fonction | `_part(section, incoming)` | 35 | Valide une section recue ; une cle vide conserve la cle deja enregistree. |
| fonction | `_direct_change(part, stored, incoming)` | 60 | Vrai si l'on regle ou active une cle directe (reserve a l'administrateur). Desactiver reste libre. |
| fonction | `_check_admin(password)` | 69 | Mot de passe administrateur : celui donne dans la page, ou celui memorise sur ce PC (verifie par le relais). |
| fonction | `_allow(url)` | 82 | — |
| fonction | `apply(engine)` | 89 | Applique les reglages sans redemarrer : nouvelle traduction au prochain Demarrer. |
| fonction | `handle(message, engine=None)` | 99 | — |

### `moteur-local/configurer_ia.py`

```text
GUIDE -- fenetre Windows (Tkinter) pour choisir le service IA et coller la cle API.
Lancee par CONFIGURER_IA_EN_LIGNE.vbs et par le bouton 'IA en ligne' de Polyglot Video.
restart_engine() redemarre le moteur pour appliquer le reglage.
```

*Fenetre de reglage de l'IA en ligne de Polyglot (cle API, service, modele, test).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `allow_host(url)` | 36 | Dans un programme ou le blocage Internet est actif (Polyglot Video), autoriser le service teste. |
| fonction | `restart_engine()` | 47 | Redemarre seulement le moteur Polyglot de ce dossier pour appliquer les reglages. |
| **classe** | **Section** | 62 | — |
| méthode | `Section.__init__(self, dialog, parent, title, part, providers, speech)` | 63 | — |
| méthode | `Section.provider_key(self)` | 109 | — |
| méthode | `Section.provider_changed(self)` | 112 | — |
| méthode | `Section.update_url_state(self)` | 120 | — |
| méthode | `Section.open_keys(self)` | 124 | — |
| méthode | `Section.values(self)` | 129 | — |
| méthode | `Section.say(self, text, ok=True)` | 133 | — |
| méthode | `Section.background(self, work, done)` | 137 | — |
| méthode | `Section.list_models(self)` | 149 | — |
| méthode | `Section.test(self)` | 172 | — |
| **classe** | **Dialog** | 193 | Fenetre « IA en ligne ». Tout le monde : code d'acces GUELAGLOU donne par l'administrateur (la cle reste sur le relais, jamais sur ce PC). Administrateur (mot de passe verifie par le relais) : cles directes de ce PC, cles du relais, testeurs. |
| méthode | `Dialog.__init__(self, master=None, on_saved=None)` | 198 | — |
| méthode | `Dialog.say_code(self, text, ok=True)` | 309 | ---- code d'acces |
| méthode | `Dialog.check_code(self)` | 313 | — |
| méthode | `Dialog.show_status(self, status, error)` | 330 | — |
| méthode | `Dialog.relay_part(self, enabled, model)` | 353 | — |
| méthode | `Dialog.ask_admin(self)` | 358 | ---- administrateur |
| méthode | `Dialog.admin_refused(self, message, was_remembered)` | 379 | — |
| méthode | `Dialog.admin_ok(self, password)` | 385 | — |
| méthode | `Dialog.save(self)` | 394 | — |
| **classe** | **AdminWindow** | 436 | Administration du relais : cles du relais (jamais envoyees aux testeurs), testeurs et codes, usage. |
| méthode | `AdminWindow.__init__(self, dialog)` | 439 | — |
| méthode | `AdminWindow.call(self, action, done, **data)` | 457 | ---- appels au relais (dans un fil) |
| méthode | `AdminWindow.fail(self, message)` | 469 | — |
| méthode | `AdminWindow.build_people(self, tabs)` | 473 | ---- testeurs |
| méthode | `AdminWindow.refresh(self)` | 502 | — |
| méthode | `AdminWindow.selected(self)` | 530 | — |
| méthode | `AdminWindow.person_form(self, title, person=None)` | 537 | Petit formulaire : nom, limites par jour, date de fin. Renvoie un dict ou None. |
| méthode | `AdminWindow.show_code(self, name, code)` | 585 | — |
| méthode | `AdminWindow.new_person(self)` | 612 | — |
| méthode | `AdminWindow.edit_person(self)` | 625 | — |
| méthode | `AdminWindow.toggle_person(self)` | 633 | — |
| méthode | `AdminWindow.new_code(self)` | 639 | — |
| méthode | `AdminWindow.delete_person(self)` | 655 | — |
| méthode | `AdminWindow.build_keys(self, tabs)` | 662 | ---- cles du relais |
| méthode | `AdminWindow.relay_provider_changed(self, part)` | 702 | — |
| méthode | `AdminWindow.fill_keys(self)` | 709 | — |
| méthode | `AdminWindow.relay_values(self, part)` | 722 | — |
| méthode | `AdminWindow.relay_save(self, part)` | 729 | — |
| méthode | `AdminWindow.relay_models(self, part)` | 752 | — |
| méthode | `AdminWindow.build_password(self, tabs)` | 772 | ---- mot de passe |
| méthode | `AdminWindow.change_password(self)` | 784 | — |
| fonction | `open_dialog(master=None, on_saved=None)` | 804 | — |

### `moteur-local/contextual_translation.py`

*Reprise locale bornée avec préfixe traduit, sans dupliquer l'historique.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `contextual_translation(translation, text, history, budget=0.8)` | 9 | — |

### `moteur-local/decoupage_phrases.py`

```text
GUIDE -- decoupage d'un texte en phrases avant traduction (Phase 1).
 - split_sentences(text) -> liste de (phrase, separateur) ; "".join(p + s) redonne le texte d'origine.
 - ABREVIATIONS : mots suivis d'un point qui NE terminent PAS une phrase (M., Dr., etc., e.g....).
   Ajouter une abreviation ici si une coupure tombe au mauvais endroit.
 - LONGUEUR_MAX : une phrase plus longue est recoupee sur ; : ou , pour rester dans ce que
   NLLB et Argos traduisent bien (au-dela, la qualite baisse).
```

*Decoupage en phrases sans modele ni Internet (expressions regulieres uniquement).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_fin_valide(texte_avant, suite)` | 30 | Vrai si le point trouve termine vraiment la phrase (pas une abreviation, une initiale, un nombre). |
| fonction | `_recouper(phrase)` | 47 | Recoupe une phrase trop longue sur ; : puis , (en gardant les separateurs). |
| fonction | `split_sentences(text)` | 81 | Decoupe le texte en [(phrase, separateur)] ; la concatenation redonne exactement le texte. |

### `moteur-local/diagnostic_espace.py`

*Diagnostic en lecture seule des composants installés ; aucun nettoyage.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `linked(path)` | 8 | Détecte les liens et points de jonction à ne pas parcourir dans un diagnostic disque. |
| fonction | `measure(path)` | 17 | Mesure la taille d’un dossier sans suivre les liens et sans supprimer de fichier. |
| fonction | `collect(root)` | 39 | Collecte séparément les tailles des environnements, modèles, journaux et autres fichiers du dossier moteur. |
| fonction | `format_report(report)` | 57 | Transforme les mesures disque en explications lisibles et en actions prudentes. |
| fonction | `main()` | 74 | — |

### `moteur-local/engine.py`

```text
GUIDE (pour modifier) -- coeur du moteur : reconnaissance (Whisper) + traduction.
 - process()            : traite une fenetre de son envoyee par l'extension ; filtres anti-repetition
                          (anti_repetition.py) et relance sans VAD pour le chant.
 - prepare_recognition() / recognize() : choisit Whisper local ou la reconnaissance en ligne (cloud_ai),
                          avec retour automatique a Whisper si le service en ligne echoue.
 - translate_text()     : choisit le traducteur. Phrases finales en/fr/es -> NLLB-200 (NllbFirst),
                          brouillons -> Argos (rapide). IA en ligne -> CloudExpert si activee.
 - Pour ajouter une langue : une ligne dans langues_nllb.py (table unique des 202 langues NLLB-200).
```

*Moteur local réel : aucun service cloud, aucune clé API, aucun texte simulé.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `recognition_tokens(text)` | 34 | Découpe le texte en unités comparables, y compris les caractères chinois, pour suivre les révisions audio. |
| fonction | `translation_input(text, language, domain)` | 41 | Précise le sens de certains mots dans le domaine choisi avant traduction, sans modifier la transcription affichée. |
| fonction | `stable_passage_boundary(prefix, previous, following, language)` | 52 | Frontière courte et prudente, pas un analyseur sémantique. |
| **classe** | **LocalSentenceSplitter** | 80 | Découpe les courts extraits audio sans modèle ni accès réseau. |
| méthode | `LocalSentenceSplitter.__init__(self, pkg)` | 87 | — |
| méthode | `LocalSentenceSplitter.split_sentences(self, text)` | 90 | — |
| fonction | `configure_local_translation(module)` | 94 | Configure le découpage local Argos pour éviter un téléchargement implicite de Stanza. |
| **classe** | **LocalEngine** | 104 | — |
| méthode | `LocalEngine.__init__(self)` | 105 | — |
| méthode | `LocalEngine.ensure_audio_ready(self)` | 132 | Charge Whisper une seule fois, à la première demande audio. |
| méthode | `LocalEngine.prepare_recognition(self)` | 153 | Reconnaissance en ligne si elle est configuree et fonctionne, sinon Whisper local. |
| méthode | `LocalEngine.recognize(self, window, options)` | 169 | Lance la reconnaissance ; en cas d'echec du service en ligne, bascule sur Whisper local. |
| méthode | `LocalEngine.learned_vocabulary(self, language)` | 185 | Mots appris par GUELAGLOU (noms propres, mots rares des videos) pour aider la reconnaissance ; garde 5 min. |
| méthode | `LocalEngine.configure_session(self, options)` | 202 | Valide les préférences puis initialise vocabulaire, corrections, glossaire, expert et contexte de cette session. |
| méthode | `LocalEngine.reset_session(self)` | 223 | Réinitialise fenêtres audio, horodatages, identifiants et cache pour une nouvelle capture. |
| méthode | `LocalEngine.require_languages(self, source, target)` | 242 | Vérifie que la paire demandée possède une route locale ; signale un modèle manquant avant de traduire. |
| méthode | `LocalEngine.translate_text(self, text, language, target, final=False)` | 260 | Traduit un passage : correction personnelle prioritaire, puis expert facultatif ou moteur classique avec glossaire et contexte. |
| méthode | `LocalEngine.cache_translation(self, key, value)` | 339 | Mémorise une traduction dans un cache borné et ajoute les avis heuristiques de relecture pour les passages finaux. |
| méthode | `LocalEngine.take_notices(self)` | 354 | Retourne les avis de traduction accumulés et vide leur file pour éviter de les afficher deux fois. |
| méthode | `LocalEngine.reset_translation_context(self)` | 359 | Efface les deux passages précédents et la paire de langues courante. |
| méthode | `LocalEngine.remember_translation(self, original, translated, language, target, bounded, uncertain=())` | 364 | Conserve au plus deux passages complets et fiables comme contexte ; ignore les fragments incertains ou forcés. |
| méthode | `LocalEngine.translate_final_caption(self, text, language, target, bounded)` | 376 | Traduit un passage final puis enregistre son contexte pour le passage suivant. |
| méthode | `LocalEngine.translation_tag(self, language, target)` | 383 | Nom du traducteur qui produira la traduction (sert de cle a la memoire). |
| méthode | `LocalEngine.sentence_groups(self, sentences)` | 398 | Une phrase par groupe : NLLB saute parfois une phrase quand on lui en donne plusieurs (verifie sur le PC le 15/12/2026). Les separateurs vides de tete restent seuls. |
| méthode | `LocalEngine.translate_sentence(self, sentence, language, target)` | 403 | Traduit une phrase. Paires fr/en/es : phrase tres courte -> Argos ; sinon NLLB, et Argos si NLLB rend une traduction anormalement courte (phrase perdue). |
| méthode | `LocalEngine.too_short(self, source_text, value, language, target)` | 416 | Vrai si la traduction semble avoir perdu une partie (beaucoup plus courte que l'original). |
| méthode | `LocalEngine.translate_passage(self, text, language, target)` | 422 | Traduit un passage de page web : decoupe en phrases (decoupage_phrases.py), reprend les phrases deja traduites dans la memoire (memoire_traductions.py) et ne traduit que les nouvelles. En cas de probleme imprevu, l'ancienne methode (translate_final_caption) est utilisee. |
| méthode | `LocalEngine._translate_passage(self, text, language, target)` | 434 | — |
| méthode | `LocalEngine.result(self, original, language, target, final, bounded=False)` | 484 | Construit une mise à jour de sous-titre avec identifiant, révision, état final, langues et repères temporels. |
| méthode | `LocalEngine.advance(self, original)` | 500 | Avance le contexte de reconnaissance et efface le passage audio déjà finalisé. |
| méthode | `LocalEngine.process(self, audio: bytes, source: str, target: str)` | 508 | Réévalue une fenêtre audio courte ; les mises à jour partagent un ID. |
| méthode | `LocalEngine.finish(self, target)` | 642 | Stabilise la dernière proposition disponible à l'arrêt explicite. |

### `moteur-local/gpu.py`

```text
GUIDE -- acceleration NVIDIA de Whisper (carte graphique, CUDA 12 + cuDNN 9).
 - enable_cuda() : rend visibles les bibliotheques NVIDIA installees par pip (paquets nvidia-cublas-cu12,
   nvidia-cudnn-cu12) avant de charger Whisper. Sans elles, tout continue sur le processeur.
 - load_whisper(nom) : charge Whisper sur la carte NVIDIA (float16) si possible, sinon processeur (int8).
   Renvoie (modele, "carte NVIDIA" ou "processeur").
Licence des bibliotheques NVIDIA : licence NVIDIA (gratuite, redistribution autorisee).
```

*Chargement de Whisper sur la carte graphique NVIDIA, avec retour automatique au processeur.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `enable_cuda()` | 17 | Ajoute les dossiers bin des paquets NVIDIA au chemin de recherche des DLL (Windows). |
| fonction | `cuda_available()` | 35 | — |
| fonction | `load_whisper(name, threads=4)` | 44 | Whisper sur la carte NVIDIA si possible (essai reel), sinon sur le processeur. |
| fonction | `installed(name)` | 62 | Le modele Whisper est-il deja telecharge (cache Hugging Face dans models/) ? |

### `moteur-local/install_african_models.py`

*Téléchargement volontaire et conversion CPU int8 dans un environnement séparé.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `install(name, root=ROOT / 'models' / 'african')` | 16 | Télécharge puis convertit le modèle africain demandé après vérification de RAM et disque ; écrit les fichiers dans models/african. |
| fonction | `main()` | 73 | — |

### `moteur-local/install_models.py`

*Installation initiale uniquement : télécharge les modèles libres nécessaires.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `install_translation_models(packages)` | 8 | Télécharge uniquement les paires Argos manquantes et conserve les paquets déjà installés. |
| fonction | `main()` | 23 | — |

### `moteur-local/install_precision.py`

*Téléchargement facultatif du modèle précis, pendant l'installation uniquement.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main()` | 5 | — |

### `moteur-local/install_voice.py`

*Installation volontaire d'une voix ; jamais appelée par le moteur.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main()` | 14 | — |

### `moteur-local/installer_chatterbox.py`

```text
GUIDE -- installe Chatterbox Multilingual (Phase 4 bis, 26/12/2026), voix d'origine plus naturelle, en option.
 Accord de l'utilisateur le 26/12/2026 : Chatterbox (MIT) dans un environnement separe, SANS pykakasi (GPL-3+,
 prononciation du japonais seulement) ni gradio (interface de demonstration inutile ici).
 Etapes :
  1. Environnement Python a part : moteur-local\.venv-chatterbox (le moteur et ses paquets ne sont pas touches).
  2. torch 2.6.0 + torchaudio 2.6.0 (BSD) : version carte NVIDIA (CUDA 12.4) si une carte est vue, sinon processeur.
  3. chatterbox-tts 0.1.7 sans ses dependances, puis ses dependances une par une (sans pykakasi ni gradio).
  4. Controle des licences de TOUS les paquets de l'environnement : arret si l'un est GPL (hors LGPL), AGPL ou non
     commercial. Liste ecrite dans moteur-local\installation-chatterbox-licences.txt.
  5. Si Chatterbox reclame pykakasi au demarrage : petit module de remplacement qui refuse le japonais
     (le japonais garde sa voix Piper dans GUELAGLOU).
  6. Telechargement du modele (moteur-local\models\chatterbox) et essai : une phrase en francais.
Usage : INSTALLER_CHATTERBOX.cmd (Internet une seule fois, environ 5 a 6 Go en tout).
```

*Installation de Chatterbox Multilingual dans un environnement Python separe.*

Réglages : `STUB_PYKAKASI` (l. 53) — Remplacement de pykakasi installe par GUELAGLOU (installer_chatterbox.py, 26/12/2026).

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `interdit(text)` | 32 | Licence non autorisee ? GPL ou AGPL (la LGPL est acceptee, comme pour FFmpeg) ou usage non commercial. |
| fonction | `run(*args, check=True)` | 62 | — |
| fonction | `has_nvidia()` | 70 | — |
| fonction | `check_licences()` | 74 | — |
| fonction | `main()` | 90 | — |

### `moteur-local/installer_kokoro.py`

```text
GUIDE -- installe les voix Kokoro-82M (doublage, 8 langues : en fr es it pt hi ja zh).
 - Paquet Python kokoro-onnx (MIT) + onnxruntime (MIT) + espeak-ng (GPL-3.0, lecture des mots).
 - Modele kokoro-v1.0.onnx (Apache-2.0, ~310 Mo) et voices-v1.0.bin dans models/kokoro.
Usage : INSTALLER_KOKORO.cmd (Internet une seule fois).
```

*Installation de Kokoro-82M pour le doublage.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main()` | 16 | — |

### `moteur-local/installer_locuteurs.py`

```text
GUIDE -- installe la reconnaissance des personnes qui parlent (Phase 3, 24/12/2026).
 - Paquet sherpa-onnx (Apache-2.0) : version Windows toute faite (pip), fonctionne sur le processeur.
 - Modele pyannote segmentation-3.0 (MIT, (c) CNRS, environ 7 Mo) : archive officielle de sherpa-onnx,
   decompressee dans models/locuteurs/sherpa-onnx-pyannote-segmentation-3-0 (avec son fichier LICENSE).
 - Modele WeSpeaker CAM++ VoxCeleb (Apache-2.0, poids CC BY 4.0, environ 29 Mo) : models/locuteurs.
   Adresses : publications GitHub de sherpa-onnx (le nom « speaker-recongition-models » contient une faute
   de frappe d'origine : il ne faut pas la corriger). En secours : copie Hugging Face (csukuangfj).
 - Essai a la fin : 4 s de son synthetique passent dans locuteurs.diarize().
Usage : INSTALLER_LOCUTEURS.cmd (Internet une seule fois). Relancer ne retelecharge rien.
```

*Installation de la reconnaissance des personnes (sherpa-onnx) pour GUELAGLOU.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `pip(*args)` | 24 | — |
| fonction | `download(url, path)` | 28 | Telecharge url dans path (fichier .part puis renomme : un telechargement coupe ne laisse rien de faux). |
| fonction | `main()` | 41 | — |

### `moteur-local/installer_mms.py`

*Installe la reconnaissance de la parole Meta MMS (facebook/mms-1b-all) pour les langues de reconnaissance_mms.CODES (11 langues africaines au depart, 68 depuis le 26/12/2026). Relancer ce programme ajoute seulement les modules qui manquent : rien n'est supprime.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main(report=print)` | 25 | — |

### `moteur-local/installer_nllb.py`

*Installe le modele de traduction NLLB-200 (Meta, 600M, 200 langues).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main()` | 23 | — |

### `moteur-local/installer_separation_voix.py`

```text
GUIDE -- installe la separation voix / musique (Phase 2, 18/12/2026) : Demucs de Meta (licence MIT).
 - torch : garde tel quel s'il est la (version carte NVIDIA comprise) ; absent (ordinateur de test) : version
   processeur installee.
 - Paquets : demucs 4.0.1 et ses dependances pures Python (dora-search, einops, julius, openunmix, pyyaml, tqdm,
   toutes MIT ou BSD), installes SANS toucher a torch : torch (deja la, version carte NVIDIA si elle a ete
   activee) n'est jamais remplace.
 - torchaudio (BSD-2) : seulement s'il existe une version assortie a torch ; sinon separation_voix.py s'en passe.
 - Modele htdemucs (MIT, environ 80 Mo) telecharge dans models/demucs, puis essai sur 3 s de son.
Usage : INSTALLER_SEPARATION_VOIX.cmd (Internet une seule fois). Relancer ne retelecharge rien.
```

*Installation de Demucs (separation voix / musique) pour GUELAGLOU.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `pip(*args)` | 20 | — |
| fonction | `main()` | 24 | — |

### `moteur-local/installer_timbre_voix.py`

```text
GUIDE -- installe la reproduction du timbre de la voix (Phase 4, 26/12/2026) : OpenVoice V2 (licence MIT).
 - Fichiers : version ONNX int8 de moonbox-dev/OpenVoiceV2-ONNX sur Hugging Face (copie MIT du modele
   myshell-ai/OpenVoiceV2) : int8/ref_encoder.onnx (0,8 Mo) et int8/converter.onnx (33 Mo), + la licence.
   Ils vont dans moteur-local\models\timbre. Aucun paquet Python nouveau : onnxruntime et PyAV sont deja la.
 - Empreinte sha256 de chaque fichier notee dans models\timbre\polyglot-model.json (pour reperer un fichier abime).
 - Essai a la fin : une voix synthetique est convertie vers une autre (verifie les deux modeles).
Usage : INSTALLER_TIMBRE_VOIX.cmd (Internet une seule fois). Relancer ne retelecharge rien.
```

*Installation d'OpenVoice V2 (ONNX) pour garder la voix d'origine au doublage.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `sha256(path)` | 22 | — |
| fonction | `main()` | 30 | — |

### `moteur-local/installer_torch_cuda.py`

*Accelere Meta MMS (reconnaissance des langues africaines) et les voix MMS avec une carte NVIDIA.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `pip(*args)` | 15 | — |
| fonction | `main()` | 19 | — |

### `moteur-local/installer_voix_homme_femme.py`

```text
GUIDE -- installe les voix Piper de l'AUTRE GENRE (Phase 1, 18/12/2026), pour pouvoir choisir
« voix d'homme » ou « voix de femme » dans GUELAGLOU (voir voix_genre.py).
 - VOIX : une ligne par voix ajoutee : langue, genre, voix Piper (catalogue rhasspy/piper-voices),
   nom du locuteur a prendre dans une voix a plusieurs locuteurs, licence VERIFIEE avant ajout.
 - Resultat : models/voices/<langue>-<genre>.onnx (+ .onnx.json + .voix.json qui garde le locuteur et la licence).
 - Ajouter une langue = ajouter une ligne a VOIX apres avoir lu la carte du modele (MODEL_CARD) sur Hugging Face.
Voix refusees le 18/12/2026 : fr_FR-tom (AGPL-3.0), fr_FR-gilles (affinee depuis « ryan », CC BY-NC-SA 4.0).
```

*Installation des voix Piper d'homme / de femme manquantes.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `install(language, genre, key, speaker, licence, catalog)` | 21 | — |
| fonction | `main()` | 59 | — |

### `moteur-local/installer_voix_toutes.py`

*Installe une voix locale pour chaque langue de Polyglot qui en a une.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `install_python_packages()` | 31 | — |
| fonction | `install_piper()` | 36 | — |
| fonction | `install_mms()` | 60 | — |

### `moteur-local/languages.py`

```text
GUIDE -- listes des langues du moteur local.
 Depuis le 18/12/2026, toutes les langues viennent de la TABLE UNIQUE langues_nllb.py (202 langues de
 NLLB-200 + le baoule). Pour ajouter une langue : une ligne dans langues_nllb.LANGUES, rien d'autre ici.
 - AUDIO_LANGUAGES      : langues que Whisper peut ECOUTER quand l'utilisateur les choisit (langue source).
 - AUTO_DETECT_LANGUAGES: langues acceptees par la DETECTION AUTOMATIQUE (« Automatique ») : on garde les
                          25 langues d'avant pour que la detection reste fiable avec les petits modeles
                          Whisper (tiny/base confondent facilement francais/catalan/occitan...).
 - AFRICAN_LANGUAGES    : dioula, baoule, wolof (sans ecoute Whisper : sous-titres ou Meta MMS).
 - NLLB_ROUTED          : langues traduites par NLLB-200 (toutes sauf en/fr/es/zh, traduites par Argos).
 - NLLB_PREFERRED       : paires frequentes ou NLLB remplace Argos pour les phrases finales.
```

*Langues exposées et modèles directs nécessaires au réseau de traduction.*

Réglages : `AUDIO_LANGUAGES` (l. 18) — + toutes les langues Whisper presentes dans NLLB-200

### `moteur-local/langues_nllb.py`

```text
GUIDE -- TABLE UNIQUE DES LANGUES DE GUELAGLOU (202 langues de NLLB-200), ajoutee le 18/12/2026.
 Chaque ligne de LANGUES : (code GUELAGLOU, code NLLB, nom affiche en francais, code Whisper ou None).
  - code GUELAGLOU : code ISO 639-1 (2 lettres) s'il existe, sinon ISO 639-3 (3 lettres). Les variantes
    d'ecriture ont un suffixe en minuscules (ex. « zh-hant », « ace-arab ») : c'est le format accepte
    par terminology.LANGUAGE_CODE et par le serveur.
  - code NLLB : jeton de langue du modele (liste FLORES-200). Les 202 jetons ont ete releves dans
    models/african/nllb/tokenizer.json le 18/12/2026 ; verifier_codes_nllb() refait ce controle.
  - nom affiche : NE PAS changer le nom des 36 langues d'origine (ex. « Dioula (expérimental) ») :
    glou_video_prefs.json et « Mes travaux » retrouvent la langue choisie par son nom.
  - code Whisper : la langue peut etre ECOUTEE par Whisper (liste de faster_whisper/tokenizer.py),
    seulement quand le code Whisper est le meme que le code GUELAGLOU (sinon None : le code est
    passe tel quel a Whisper). Le cantonais (yue) n'existe que dans Whisper large-v3 : laisse a None.
 Pour AJOUTER une langue : une ligne ici suffit (traduction). Reconnaissance par Meta MMS :
 reconnaissance_mms.CODES ; voix : voix_genre.KOKORO, models/voices (Piper) ou models/voices_mms (MMS).
 Fonctions utiles :
  - capacites(code) : ce qui marche SUR CE PC pour une langue (traduction, ecoute, doublage).
  - resume_capacites(code) : la meme chose en une courte phrase (affichee dans les listes).
  - verifier_codes_nllb() : codes NLLB absents du modele installe (liste vide = tout va bien).
Licence du modele NLLB-200 : CC-BY-NC-4.0 (accepte par l'utilisateur, GUELAGLOU n'etant pas vendu).
```

*Table des 202 langues de NLLB-200 et capacites de chaque langue sur ce PC.*

Réglages : `TOKENS` (l. 237) — code GUELAGLOU -> jeton NLLB ; `NOMS` (l. 238) — code -> nom affiche ; `WHISPER` (l. 239) — langues que Whisper peut ecouter

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `verifier_codes_nllb(dossier=NLLB_DIR)` | 254 | Codes GUELAGLOU dont le jeton NLLB est ABSENT du modele installe (liste vide = tout est accepte). Lit tokenizer.json (sans charger le modele). Renvoie None si le modele n'est pas installe. |
| fonction | `_mms_ecoute()` | 267 | Langues que Meta MMS sait ecouter sur ce PC (adaptateurs installes), et celles qu'il saurait ecouter. |
| fonction | `capacites(code, rafraichir=False)` | 279 | Ce qui marche pour une langue SUR CE PC : {"traduction": "NLLB-200" \| "Modèle baoulé" \| None, "ecoute": "Whisper" \| "Meta MMS" \| None,             (reconnaissance de la voix, langue source) "doublage": "Kokoro" \| "Piper" \| "Meta MMS" \| None,  (voix traduite, langue cible) "a_installer": [textes]}                      … |
| fonction | `resume_capacites(code)` | 326 | Courte phrase pour les listes : « texte · écoute Whisper · voix Piper ». Sans voix ni ecoute : « texte seulement ». Rien d'installe : « à installer ». Ajoute « qualité incertaine » pour QUALITE_INCERTAINE. |
| fonction | `tableau_capacites()` | 345 | Toutes les langues : [(code, nom, jeton NLLB, traduction, ecoute, doublage)] (pour la documentation). |

### `moteur-local/launcher.py`

*Lanceur Windows sans console, avec journal rotatif et verrou d'instance.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **LogStream** | 12 | — |
| méthode | `LogStream.isatty(self)` | 14 | — |
| méthode | `LogStream.__init__(self, logger)` | 15 | — |
| méthode | `LogStream.write(self, text)` | 16 | — |
| méthode | `LogStream.flush(self)` | 23 | — |
| fonction | `show_startup_error(detail)` | 26 | Présente un échec du lancement caché sur Windows, sans bloquer les tests. |
| fonction | `run()` | 34 | Configure le journal rotatif du lancement en arrière-plan et exécute le serveur local. |

### `moteur-local/local_translate.py`

*Adaptateur léger : mêmes modèles Argos, exécution directe CTranslate2.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **Hypothesis** | 12 | — |
| fonction | `split_paragraph(paragraph)` | 17 | Phrases d'un paragraphe. Phase 1 : decoupage_phrases.py (ne coupe plus apres M., Dr., e.g...) ; l'ancien decoupage reste en secours si le nouveau echoue. |
| **classe** | **DirectTranslation** | 27 | — |
| méthode | `DirectTranslation.__init__(self, pkg, settings, translator_factory)` | 28 | — |
| méthode | `DirectTranslation.translate(self, text)` | 34 | — |
| méthode | `DirectTranslation.hypotheses(self, text, num_hypotheses=1)` | 37 | Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur. |
| **classe** | **IdentityTranslation** | 69 | — |
| méthode | `IdentityTranslation.translate(self, text)` | 70 | — |
| méthode | `IdentityTranslation.hypotheses(self, text, num_hypotheses=1)` | 71 | Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur. |
| **classe** | **PivotTranslation** | 76 | — |
| méthode | `PivotTranslation.__init__(self, route)` | 77 | — |
| méthode | `PivotTranslation.translate(self, text)` | 78 | — |
| méthode | `PivotTranslation.hypotheses(self, text, num_hypotheses=1)` | 79 | Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur. |
| **classe** | **Language** | 90 | — |
| méthode | `Language.__init__(self, code, direct)` | 91 | — |
| méthode | `Language.get_translation(self, target)` | 96 | Retourne une traduction directe, identité ou une route par langues pivots, sans charger les poids inutilement. |
| fonction | `get_installed_languages()` | 116 | Inventorie les paquets Argos installés et construit leurs routes CTranslate2 légères. |

### `moteur-local/locuteurs.py`

```text
GUIDE -- Phase 3 (24/12/2026) : DISTINGUER LES PERSONNES QUI PARLENT (« qui parle quand »).
 Outils (acceptes par l'utilisateur le 24/12/2026, aucun n'est GPL / AGPL / non commercial) :
  - sherpa-onnx (Apache-2.0) : fait tourner le tout sur le processeur, sans carte NVIDIA ;
  - pyannote segmentation-3.0 (MIT, (c) CNRS) : repere les changements de personne (6 Mo) ;
  - WeSpeaker CAM++ VoxCeleb (Apache-2.0, poids CC BY 4.0) : « empreinte » de chaque voix (29 Mo).
 Installation : moteur-local\INSTALLER_LOCUTEURS.cmd (installer_locuteurs.py), modeles dans models\locuteurs.
 Fonctions :
  - installed()               : outils et modeles presents ?
  - diarize(audio, ...)       : son 16 kHz mono -> tours de parole [(debut, fin, personne)], personnes 1, 2, 3...
                                numerotees dans l'ordre ou elles parlent pour la premiere fois.
  - guess_genre(audio, tours) : {personne: "homme" | "femme" | None} d'apres la hauteur de la voix (F0).
  - assign(items, tours)      : met « locuteur » sur chaque phrase (la personne qui parle le plus pendant la phrase).
  - reglage() / set_reglage() : « non » | « oui » | « oui_exports » (noms aussi dans les fichiers exportes),
                                garde dans glou_video_prefs.json (cle « personnes »).
  - with_names(items)         : copies des phrases avec « Nom : » devant (exports texte et sous-titres).
  - calculer_a_part(audio, dossier, progress, stop) : fait diarize + guess_genre dans un PROGRAMME SEPARE
                                (24/12/2026). sherpa-onnx apporte son propre onnxruntime.dll, different de celui
                                des voix Kokoro et de la lecture d'image : les deux dans le meme programme
                                faisaient planter GUELAGLOU Video sans message. Lance « python locuteurs.py
                                calculer <son.npy> <resultat.json> » ; un plantage n'arrete plus que ce calcul.
  - merge_similar(audio, tours) : regroupe les personnes trop decoupees (voix qui se ressemblent) et rattache
                                les tout petits morceaux a leurs voisins (24/12/2026).
 Reglages fins : THRESHOLD (plus haut = moins de personnes trouvees), MERGE_SIMILARITY (fusion des voix
 ressemblantes), SMALL_SHARE / SMALL_SECONDS (petits morceaux), PITCH_LIMIT (Hz, homme / femme).
```

*Reconnaissance des personnes qui parlent (diarisation) avec sherpa-onnx, hors ligne.*

Réglages : `THRESHOLD` (l. 39) — seuil de regroupement des voix (valeur conseillee par sherpa-onnx) ; `PITCH_LIMIT` (l. 40) — hauteur moyenne de la voix : en dessous -> voix d'homme, au-dessus -> voix de femme ; `MERGE_SIMILARITY` (l. 41) — regroupement (24/12/2026) : deux « personnes » dont les voix se ressemblent plus que ce ; `SMALL_SHARE` (l. 43) — une « personne » qui parle moins de 1 % du temps (et moins de 20 s) est rattachee ; `SMALL_SECONDS` (l. 44) — a la personne qui parle juste avant ou juste apres ; `CALC_LOG` (l. 330) — journal du programme separe (etapes, temps, erreurs)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `installed()` | 48 | sherpa-onnx et les deux modeles sont-ils installes ? |
| fonction | `reglage()` | 54 | Reglage de l'utilisateur ; par defaut « oui » une fois les outils installes. |
| fonction | `set_reglage(value, prefs=None)` | 63 | Enregistre le reglage dans le dictionnaire des preferences (prefs) de GUELAGLOU Video s'il est donne, sinon directement dans glou_video_prefs.json. |
| fonction | `names_in_exports()` | 79 | — |
| fonction | `diarize(audio, num_speakers=None, progress=None, cancel=None)` | 83 | audio : tableau float32 mono a 16 kHz. num_speakers : nombre de personnes s'il est connu (sinon trouve tout seul). progress(fraction) ; cancel : threading.Event pour arreter. Renvoie [(debut, fin, personne)]. |
| fonction | `_threads()` | 118 | — |
| fonction | `merge_similar(audio, turns, log=None)` | 123 | Regroupe les personnes trop decoupees (24/12/2026). Sur 68 min d'interview, sherpa-onnx avait trouve 18 « personnes » pour 2 vraies : le journaliste etait coupe en une quinzaine de morceaux. 1. Empreinte moyenne de chaque personne (ses passages les plus longs, 60 s au plus). 2. Fusion des deux personnes les plus… |
| fonction | `_pitch(samples)` | 211 | Hauteur moyenne (Hz) des passages voises d'un morceau de son, par autocorrelation. None si pas de voix. |
| fonction | `guess_genre(audio, turns, seconds=40.0)` | 234 | Genre probable de chaque personne d'apres la hauteur de sa voix (jusqu'a 40 s de parole chacune). C'est une estimation : l'utilisateur peut la corriger (clic sur le nom de la personne). |
| fonction | `assign(items, turns)` | 252 | Met item["locuteur"] = la personne qui parle le plus longtemps pendant la phrase (inchange si personne). |
| fonction | `with_names(items, names=None)` | 275 | Copies des phrases avec « Nom : » devant le texte quand la personne change (exports TXT, DOCX, PDF, SRT...). Le nom vient de la phrase (« locuteur_nom », mis par GUELAGLOU Video), sinon de names {personne: nom}. |
| fonction | `calculer_a_part(audio, dossier, progress=None, stop=None)` | 293 | Calcule tours de parole et genres dans un programme separe (voir le GUIDE). audio : float32 16 kHz mono ; dossier : dossier temporaire ; progress(fraction) ; stop : threading.Event. Renvoie (tours, genres). |
| fonction | `_log(message)` | 333 | — |
| fonction | `_main(argv)` | 342 | Programme separe : python locuteurs.py calculer <son.npy> <resultat.json> |

### `moteur-local/memoire_traductions.py`

```text
GUIDE -- memoire des traductions (Phase 1).
 - Fichier : moteur-local/memoire_traductions.sqlite3 (cree tout seul, reste sur le PC).
 - Cle : langue source + langue cible + traducteur ("local" ou "cloud:<service>") + phrase normalisee.
   Changer de traducteur ne reutilise donc pas les anciennes traductions de l'autre.
 - MAX_LIGNES : au-dela, les traductions les moins utilisees recemment sont oubliees.
 - Vider la memoire : EFFACER_MEMOIRE_TRADUCTIONS.cmd (ou memoire.clear()).
 - Desactiver : variable d'environnement POLYGLOT_MEMOIRE=0.
```

*Memoire SQLite des traductions deja faites (licence SQLite : domaine public).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `normaliser(texte)` | 20 | Phrase comparee sans espaces en trop (la casse et la ponctuation comptent : elles changent le sens). |
| **classe** | **TranslationMemory** | 25 | — |
| méthode | `TranslationMemory.__init__(self, fichier=FICHIER)` | 26 | — |
| méthode | `TranslationMemory._ouvrir(self)` | 33 | — |
| méthode | `TranslationMemory.get(self, texte, source, cible, traducteur='local')` | 44 | Traduction deja connue, ou None. Une erreur de fichier ne bloque jamais la traduction. |
| méthode | `TranslationMemory.put(self, texte, traduction, source, cible, traducteur='local')` | 63 | Enregistre une traduction (jamais une traduction vide). |
| méthode | `TranslationMemory.stats(self)` | 80 | Nombre de traductions memorisees. |
| méthode | `TranslationMemory.clear(self)` | 85 | Vide toute la memoire. |

### `moteur-local/neural_voice.py`

```text
GUIDE -- voix de l'extension. Cherche la voix Piper de la langue (models/voices/<langue>.onnx), sinon voix MMS
(voix_mms.py), et renvoie le son en WAV base64. Ajouter une voix = installer_voix_toutes.py.
Phase 1 (18/12/2026) : voix d'homme ou de femme selon le reglage commun glou_voix.json (voix_genre.py),
choisi dans GUELAGLOU Video : l'extension n'a rien a changer, le moteur prend la bonne voix.
```

*Voix Piper optionnelles déjà installées, sans téléchargement implicite.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **NeuralVoice** | 13 | — |
| méthode | `NeuralVoice.__init__(self, root)` | 14 | — |
| méthode | `NeuralVoice.synthesize(self, text, language)` | 19 | Génère un WAV local avec Piper et la voix installée ; signale une voix absente au lieu de l’inventer. |

### `moteur-local/offline_guard.py`

```text
GUIDE -- garde reseau : bloque toute connexion sauf 127.0.0.1 et les services IA actives
(cloud_ai.allowed_hosts()). C'est ce qui garantit le mode 100 % hors ligne par defaut.
```

*Bloque les connexions sortantes autres que localhost dans le moteur en marche.*

Réglages : `ALLOWED_HOSTS` (l. 8) — services d'IA en ligne choisis par l'utilisateur (ia_en_ligne.json)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `refresh_allowed()` | 12 | Autorise uniquement les adresses des services en ligne activés par l'utilisateur. |
| fonction | `is_local(host)` | 22 | Vérifie qu’un hôte correspond à localhost ou à une adresse IP de boucle locale. |
| fonction | `enable()` | 30 | Installe les garde-fous réseau Python pour refuser les connexions sortantes hors de l’ordinateur. |

### `moteur-local/preferences.py`

*Préférences locales bornées : vocabulaire indicatif et corrections exactes.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `validate_preferences(options)` | 34 | Valide et borne toutes les options reçues avant de les confier aux moteurs locaux. |
| fonction | `normalized(text)` | 78 | Normalise casse et espaces pour comparer une phrase avec les corrections personnelles. |

### `moteur-local/reconnaissance_mms.py`

```text
GUIDE -- reconnaissance de la parole Meta MMS (facebook/mms-1b-all) pour les langues que Whisper ne connait pas :
dioula, baoule, wolof, igbo, bambara, akan/twi, ewe, moore, peul, zoulou, kinyarwanda, et depuis le 26/12/2026
57 autres langues traduites par NLLB-200 (xhosa, tigrigna, kabyle, fon, kikuyu, sango, luganda, cebuano...).
 - CODES        : code GUELAGLOU -> codes MMS (ISO 639-3) essayes dans l'ordre.
 - installed()  : modele present dans models/mms-1b-all (installer_mms.py / INSTALLER_MMS.cmd).
 - MMS          : charge le modele une fois (carte NVIDIA en float16 si possible), change d'« adaptateur »
                  de langue a la demande (2 Mo chacun) et renvoie des phrases horodatees (debut, fin, texte).
                  Carte NVIDIA : float16, 14 fois plus vite que le temps reel (mesure RTX 3070 : 1,2 s pour 16,8 s).
                  Processeur avec 5 Go libres : modele normal (environ 2 fois plus lent que le temps reel).
                  Petit ordinateur (moins de 5 Go libres) : modele compresse en int8 (0,6 Go au lieu de 4 Go,
                  meme texte, mais environ 4 fois plus lent que le temps reel ; changer de langue le recharge).
Le modele ne connait pas la ponctuation ni les majuscules : les phrases sont coupees aux pauses de la voix.
Licence du modele : CC-BY-NC 4.0 (usage non commercial). Accepte par l'utilisateur le 16/12/2026.
```

*Reconnaissance de la parole Meta MMS pour les langues africaines absentes de Whisper.*

Réglages : `FRAME` (l. 43) — une sortie du modele toutes les 20 ms

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `info()` | 46 | — |
| fonction | `installed()` | 53 | — |
| fonction | `code_for(language)` | 57 | Code MMS installe pour une langue GUELAGLOU (None si absent). |
| fonction | `supported()` | 63 | — |
| fonction | `speech_regions(audio, rate=RATE, max_len=18.0)` | 67 | Passages parles (debut, fin) en secondes, trouves par l'energie du son ; morceaux de 18 s au plus. |
| fonction | `capacite_free()` | 104 | — |
| **classe** | **MMS** | 112 | — |
| méthode | `MMS.get(cls)` | 117 | — |
| méthode | `MMS.__init__(self)` | 123 | — |
| méthode | `MMS._load(self, code)` | 163 | — |
| méthode | `MMS.use(self, code)` | 178 | — |
| méthode | `MMS._words(self, audio)` | 189 | — |
| méthode | `MMS.transcribe(self, audio, language, max_words=14, pause=0.6)` | 200 | audio : float32 mono 16 kHz. Renvoie [(debut, fin, texte)] relatifs au debut de l'audio. |

### `moteur-local/resources.py`

*Profils prudents au démarrage ; aucun téléchargement pendant l'utilisation.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **Resources** | 10 | — |
| **classe** | **Profile** | 16 | — |
| fonction | `detect_resources()` | 23 | Mesure les cœurs utilisables et la RAM disponible en tenant compte de l’affinité du processus. |
| fonction | `choose_profile(resources, mode='auto')` | 40 | Choisit tiny, base ou small et limite les threads selon RAM disponible, CPU et préférence de précision. |
| fonction | `installed_model(root, name)` | 53 | Vérifie la présence des trois fichiers essentiels d’un modèle Whisper déjà téléchargé. |
| fonction | `load_model(factory, root, profile)` | 62 | Charge un modèle Whisper installé hors ligne ; tente un modèle plus petit après un manque de mémoire. |

### `moteur-local/runtime_tools.py`

*Commandes de maintenance utilisateur, sans dépendance Python supplémentaire.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `select_runtime(root=ROOT)` | 25 | Retourne (python, profil léger), en respectant une installation déplacée. |
| fonction | `_receive(sock, length)` | 46 | Lit exactement length octets ou signale une connexion fermée. |
| fonction | `probe_engine(host='127.0.0.1', port=47833, timeout=2)` | 57 | Sonde WebSocket bornée, sans prendre la session de traduction. |
| fonction | `write_diagnostic(root=ROOT)` | 108 | Écrit un rapport local sans audio, transcription, jeton ni journal brut. |
| fonction | `stop_engine(root=ROOT)` | 134 | Arrête seulement les lanceurs du dossier choisi, via l'outil installé. |
| fonction | `start_engine(root=ROOT, precision=False, visible=False)` | 145 | Lance le bon Python ; le modèle audio sera chargé à la demande. |
| fonction | `main()` | 168 | Interface des raccourcis VBS et des lanceurs CMD de secours. |

### `moteur-local/separation_voix.py`

```text
GUIDE -- separation de la VOIX et de la MUSIQUE avec Demucs (Phase 2, 18/12/2026).
 - Modele : htdemucs de Meta (licence MIT, environ 80 Mo), installe par INSTALLER_SEPARATION_VOIX.cmd dans
   models/demucs. Il separe chaque son en 4 pistes (voix, batterie, basse, autres) ; GUELAGLOU garde
   « voix » et « tout le reste » (musique + bruits = son d'origine moins la voix).
 - Carte NVIDIA utilisee si torch la voit (environ 20 fois plus rapide) ; sinon le processeur (lent :
   compter a peu pres la duree de la video sur un ordinateur moyen).
 - separate(audio)   : (voix, musique) d'un son stereo 44,1 kHz, calcule par morceaux de BLOCK secondes
                       (avec PAD secondes de contexte de chaque cote) : la memoire reste petite.
 - background(video) : pour le doublage « Remplacer la voix, garder la musique » : decode le son de la video,
                       separe, et garde la musique sans voix sur le disque (cache_separation/, les KEEP_CACHE
                       dernieres separations seulement). Renvoie un Background lu par doublage.DubTrack.mix().
 - voice_16k(audio)  : mode chant de GUELAGLOU Video : la voix seule, prete pour Whisper (16 kHz mono).
Tout marche hors ligne une fois le modele installe. Sans Demucs, GUELAGLOU fonctionne comme avant.
```

*Separation voix / musique (Demucs htdemucs, MIT).*

Réglages : `MODELS` (l. 28) — dossier torch.hub : checkpoints/955717e8-8726e21a.th ; `PREF` (l. 30) — meme fichier que voix_genre.py (cle « isoler_voix_chant ») ; `CHECKPOINT_PREFIX` (l. 32) — signature du modele htdemucs (demucs/remote/files.txt) ; `OUT_RATE` (l. 34) — frequence de la piste de doublage (doublage.RATE) ; `BLOCK` (l. 35) — secondes separees d'un coup ; `PAD` (l. 36) — contexte ajoute de chaque cote d'un morceau (evite les raccords) ; `KEEP_CACHE` (l. 37) — separations gardees sur le disque

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `installed()` | 44 | Vrai si le paquet demucs ET le modele htdemucs sont presents (aucun telechargement ici). |
| fonction | `chant_setting()` | 52 | Reglage « isoler la voix en mode chant » : « auto » (seulement avec une carte NVIDIA), « oui » ou « non ». |
| fonction | `set_chant_setting(value)` | 61 | — |
| fonction | `use_for_song()` | 76 | Faut-il isoler la voix avant d'ecouter un chant ? (installe + reglage ; « auto » = carte NVIDIA seulement). |
| fonction | `_torchaudio_or_stub()` | 91 | openunmix (utilise par Demucs) importe torchaudio sans s'en servir pour la separation. S'il manque (version de torch pour carte NVIDIA sans torchaudio assorti), un module vide le remplace. |
| fonction | `load()` | 111 | Charge htdemucs une seule fois (carte NVIDIA si possible). Renvoie (modele, appareil). |
| fonction | `device_label()` | 138 | — |
| fonction | `separate(audio, progress=None, cancel=None)` | 146 | audio : tableau (2, n) float32 a 44,1 kHz. Renvoie (voix, musique), memes dimensions. progress(fraction) est appele apres chaque morceau ; cancel (threading.Event) arrete proprement. |
| fonction | `voice_16k(interleaved)` | 179 | Mode chant : son stereo entrelace 44,1 kHz (float32) -> voix seule, mono 16 kHz pour Whisper. |
| **classe** | **Background** | 192 | Musique et bruits sans la voix, gardes sur le disque (int16, 44,1 kHz stereo) ; lus a 48 kHz. |
| méthode | `Background.__init__(self, folder)` | 195 | — |
| méthode | `Background.read(self, start, count, channels=2, fallback=None)` | 202 | Musique de start a start+count (echantillons a 48 kHz depuis le debut de la video), forme (canaux, count). La ou rien n'a ete separe, fallback (le son d'origine) est rendu tel quel. |
| fonction | `_key(video, track, start, end)` | 222 | — |
| fonction | `_clean(keep)` | 232 | Ne garde que les KEEP_CACHE separations les plus recentes (dossier cache_separation de GUELAGLOU). |
| fonction | `_decode(video, track, start, end, path, cancel=None)` | 243 | Decode le son (start..end) en stereo 44,1 kHz int16 dans le fichier path. Renvoie (debut reel, echantillons). |
| fonction | `background(video, track=0, start=None, end=None, progress=None, cancel=None)` | 276 | Musique sans voix de la video (passage start..end, en secondes ; None = du debut / jusqu'a la fin). Deja calculee pour ce fichier et ce passage : relue tout de suite. progress(fraction, texte). |

### `moteur-local/server.py`

```text
GUIDE -- serveur WebSocket ws://127.0.0.1:47833 utilise par l'extension Chrome.
Les messages 'cloud.*' (reglages IA) sont traites avant l'appairage, apres controle de l'origine.
```

*Service local gratuit, compatible avec la capture de l'extension Polyglot.*

Réglages : `PORT` (l. 21) — Distinct du serveur Windows historique utilisant une API payante.

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **LocalService** | 28 | — |
| méthode | `LocalService.__init__(self, engine)` | 29 | — |
| méthode | `LocalService.handle(self, socket)` | 35 | Gère une connexion WebSocket : diagnostic, association locale, file ordonnée de commandes et libération de la session. |
| fonction | `serve_local()` | 297 | Initialise le moteur léger et ouvre le serveur WebSocket uniquement sur 127.0.0.1:47833. |
| fonction | `main()` | 315 | — |

### `moteur-local/startup.py`

*Verrou local partagé par les deux lanceurs.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `single_instance(root=ROOT)` | 10 | Empêche deux moteurs du même dossier de démarrer simultanément grâce à un verrou système libéré à la fermeture. |

### `moteur-local/terminology.py`

*Glossaire versionné, indépendant des langues actuellement installées.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `validate_terms(value)` | 7 | Valide le format versionné du glossaire, ses codes de langues, limites et doublons. |
| fonction | `matching_terms(entries, text, source, target, domain)` | 35 | Sélectionne les termes correspondant au texte, à la direction de traduction et au domaine. |
| fonction | `translate_with_terms(text, matches, translate)` | 53 | Essayer les marqueurs, puis conserver une traduction de phrase entière. |

### `moteur-local/timbre_voix.py`

```text
GUIDE -- Phase 4 (26/12/2026) : GARDER LA VOIX D'ORIGINE au doublage (reproduire le timbre de chaque personne).
 Principe : GUELAGLOU fabrique la phrase traduite avec ses voix habituelles (Kokoro, Piper ou MMS), puis le
 « convertisseur de timbre » d'OpenVoice V2 lui donne le timbre de la personne de la video. La langue n'a pas
 d'importance : cela marche pour toutes les langues qui ont deja une voix dans GUELAGLOU.
 Outil (accepte par l'utilisateur le 26/12/2026) : OpenVoice V2 (MyShell / MIT / Tsinghua, licence MIT),
 version ONNX compressee int8 de moonbox-dev/OpenVoiceV2-ONNX (meme licence MIT) : ref_encoder.onnx (0,8 Mo,
 empreinte du timbre) + converter.onnx (33 Mo, conversion). Fonctionne sur le processeur (onnxruntime deja la).
 Installation : moteur-local\INSTALLER_TIMBRE_VOIX.cmd (installer_timbre_voix.py), modeles dans models\timbre.
 Fonctions :
  - installed()                 : modeles presents ?
  - reglage() / set_reglage()   : doublage avec la voix d'origine active ou non (glou_video_prefs.json,
                                  cle « voix_origine », desactive par defaut).
  - moteur()                    : « auto » (Chatterbox si possible, voir chatterbox_voix.py) ou « openvoice ».
  - embed(samples, rate)        : empreinte du timbre (vecteur de 256 nombres) d'un son.
  - convert(samples, rate, src, tgt) : redit le son avec le timbre tgt (src = empreinte du son d'origine,
                                  None = calculee sur le son lui-meme). Renvoie (echantillons, 22050).
  - reference(audio_22k, spans) : empreinte d'une personne a partir de ses passages [(debut, fin)] (30 s au plus).
 Details techniques (identiques au pipeline.py de la version ONNX) : son a 22 050 Hz ; spectre lineaire non
 centre (bourrage miroir de 384 echantillons, fenetre de Hann periodique de 1024, pas de 256, module
 sqrt(re^2 + im^2 + 1e-6)) ; bruit gaussien de graine fixe ; tau = 0,3 (fige dans le modele).
 Usage responsable : a utiliser pour des videos dont on a les droits ou l'accord des personnes ; le fichier
 exporte porte la mention « Voix reproduite par GUELAGLOU (OpenVoice V2) » dans ses informations.
```

*Reproduction du timbre de la voix d'origine (OpenVoice V2, ONNX, hors ligne).*

Réglages : `REFERENCE_SECONDS` (l. 38) — duree maximale de voix d'origine utilisee pour l'empreinte d'une personne

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `installed()` | 44 | — |
| fonction | `reglage()` | 48 | Doublage avec la voix d'origine ? (desactive par defaut : l'utilisateur l'active en connaissance de cause) |
| fonction | `moteur()` | 56 | Moteur de la voix d'origine (Phase 4 bis) : « auto » = Chatterbox quand il est utilisable (installe, carte NVIDIA, langue prise en charge), sinon OpenVoice ; « openvoice » = toujours OpenVoice (plus rapide). |
| fonction | `set_reglage(value, prefs=None, engine=None)` | 66 | Enregistre le reglage dans prefs (dictionnaire de GUELAGLOU Video) s'il est donne, sinon dans le fichier. engine : « auto » ou « openvoice » (inchange si None). |
| fonction | `_session(path)` | 82 | Session onnxruntime (chargee une seule fois, sur le processeur). |
| fonction | `resample(samples, rate, target=RATE)` | 94 | Reechantillonnage de bonne qualite avec libswresample (PyAV, deja installe). |
| fonction | `spectrogram(samples)` | 109 | Spectre lineaire [1, 513, T] du son a 22 050 Hz (meme calcul que la version ONNX d'OpenVoice). |
| fonction | `embed(samples, rate)` | 123 | Empreinte du timbre [1, 256, 1] d'un son (n'importe quelle frequence). |
| fonction | `convert(samples, rate, src_se, tgt_se, seed=0)` | 131 | Redit le son avec le timbre tgt_se. src_se None = empreinte calculee sur le son lui-meme. Renvoie (echantillons float32, 22050). |
| fonction | `reference(audio, spans, rate=RATE)` | 148 | Empreinte d'une personne : ses passages les plus longs [(debut, fin)] en secondes, 30 s au plus, mis bout a bout. None s'il n'y a pas assez de voix (moins de 3 s). |

### `moteur-local/translation_checks.py`

*Contrôles conservateurs : signaux d'alerte, pas une note de qualité.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `numbers(text)` | 14 | Extrait les nombres écrits en chiffres et leurs occurrences pour comparer original et traduction. |
| fonction | `translation_issues(original, translated, source, target)` | 28 | Signale une sortie vide ou certains écarts de nombres et négations ; ne constitue pas une validation du sens. |

### `moteur-local/validate_translation.py`

*Teste les traductions du moteur réellement lancé, pas une simulation.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `write_report(report, output)` | 15 | Enregistre les résultats observés du test de traduction en JSON et HTML, avec échappement du texte et rappel de relecture humaine. |
| fonction | `validate(cases, url='ws://127.0.0.1:47833', engine='classic')` | 35 | Teste de vrais échanges WebSocket texte avec le moteur lancé et relève traductions, avis et temps de réponse. |
| fonction | `main()` | 91 | — |

### `moteur-local/verification_legere.py`

*Compare des textes de contrôle sur les modèles déjà installés, sans réseau.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `reference_data(module)` | 21 | Produit les traductions de référence locales utilisées pour comparer ancien et nouvel adaptateur. |
| fonction | `compare(module, items)` | 38 | Compare l’adaptateur léger aux sorties de référence sur les mêmes modèles installés. |
| fonction | `main()` | 50 | — |

### `moteur-local/verifier_langues.py`

```text
GUIDE -- verification des 202 langues de NLLB-200 (18/12/2026) : VERIFIER_LANGUES.cmd.
 1. Controle rapide : chaque code de langues_nllb.py a-t-il son jeton dans le modele installe ?
 2. Essai reel : traduit « Bonjour, comment allez-vous ? » du francais vers CHAQUE langue avec le vrai
    moteur (african_translation.AfricanTranslator, comme pendant une traduction), puis note le resultat.
 Le rapport est ecrit dans verification-langues.txt (a cote de ce fichier). Duree : 2 a 5 minutes.
 Hors ligne : aucun telechargement.
```

*Vérifie que NLLB-200 accepte et traduit chaque langue de GUELAGLOU.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `main()` | 18 | — |

### `moteur-local/voix_genre.py`

```text
GUIDE -- choix d'une voix d'HOMME ou de FEMME pour le doublage et la lecture a voix haute (Phase 1, 18/12/2026).
 - Le choix est commun a tout GUELAGLOU : il est garde dans glou_voix.json (a la racine du dossier).
   GUELAGLOU Video (doublage enregistre et voix en direct) et l'extension (lecture a voix haute) le lisent.
 - KOKORO : voix Kokoro-82M choisies pour chaque langue et chaque genre. Changer une voix = changer son nom ici
   (liste complete dans models/kokoro/voices-v1.0.bin, ex. am_michael = homme americain).
   Le francais n'a qu'une voix de FEMME dans Kokoro (ff_siwis) : la voix d'homme francaise vient de Piper.
 - PIPER : la voix installee par defaut s'appelle models/voices/<langue>.onnx. Une voix de l'autre genre,
   installee par INSTALLER_VOIX_HOMME_FEMME.cmd, s'appelle <langue>-homme.onnx ou <langue>-femme.onnx,
   avec un petit fichier <langue>-homme.voix.json qui dit quel locuteur prendre (voix a plusieurs locuteurs).
 - Si la voix du genre choisi n'existe pas pour une langue, l'autre voix est utilisee et describe() le dit.
```

*Voix d'homme ou de femme : reglage commun et choix de la voix pour chaque langue.*

Réglages : `DEFAUT` (l. 21) — comportement d'avant la Phase 1 (toutes les voix Kokoro etaient des voix de femme)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `genre()` | 42 | Genre choisi par l'utilisateur (« femme » si rien n'est encore choisi). |
| fonction | `set_genre(value)` | 51 | Enregistre le genre (ecriture atomique : un fichier a moitie ecrit ne casse pas le reglage). |
| fonction | `kokoro_voice(language, wanted=None, variant=0)` | 73 | (langue espeak, voix Kokoro, genre obtenu) ou None si Kokoro ne lit pas cette langue. variant (Phase 3) : 0 = voix habituelle, 1, 2... = autres voix du meme genre (KOKORO_AUTRES), en boucle. |
| fonction | `_ok(model)` | 87 | — |
| fonction | `_default_genre(language)` | 91 | Genre de la voix Piper par defaut <langue>.onnx (None si inconnu). |
| fonction | `piper_voice(language, wanted=None)` | 100 | Voix Piper a utiliser : (chemin du modele, numero du locuteur ou None, genre obtenu ou None), ou None. |
| fonction | `has_piper_genre(language, wanted=None)` | 121 | Vrai si une voix Piper du genre demande est installee pour cette langue. |
| fonction | `note(obtained, wanted=None)` | 127 | Petit texte ajoute a la description quand le genre demande n'existe pas pour la langue. |

### `moteur-local/voix_mms.py`

```text
GUIDE -- voix Meta MMS-TTS pour les langues africaines sans voix Piper.
MMS_CODES : code Polyglot -> code MMS (facebook/mms-tts-<code>). Licence CC-BY-NC-4.0.
```

*Voix locales Meta MMS-TTS (langues africaines sans voix Piper : dioula, haoussa, yoruba, bambara...).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `available(language)` | 16 | — |
| **classe** | **MmsVoice** | 20 | — |
| méthode | `MmsVoice.__init__(self)` | 21 | — |
| méthode | `MmsVoice.wav_bytes(self, text, language)` | 26 | — |

## video-locale

GUELAGLOU Vidéo (lecteur, transcription, doublage, exports).

### `video-locale/centre_export.py`

```text
GUIDE -- centre d'exportation de GUELAGLOU Video (bouton « Exporter ma vidéo »).
 - ExportCenter      : fenetre « Exporter ma création » : contenu, destinations (plusieurs a la fois), format,
                       resolution / ratio / cadrage, qualite, sous-titres, audio et doublage, extrait, langues
                       en plus, profils, emplacement ; apercu reel (meme rendu que l'export) et recapitulatif.
 - make_jobs()       : transforme les choix en sorties pour moteur_export.run_job (une par fichier).
 - SaveDialog        : « Enregistrer votre création » : dossier, nom, chemins complets, droits d'ecriture,
                       espace libre, taille estimee ; fichiers existants : remplacer / garder les deux / renommer.
 - ProgressModal     : progression reelle (moteur), etapes, vitesse, temps restant, pause, annulation, reduire.
 - SuccessModal      : fenetre de reussite animee (coche, cercle, confettis desactivables), recapitulatif reel.
Preferences : glou_export.json (derniers reglages, dossier par defaut, confettis) ;
profils : glou_export_profils.json.
```

*Centre d'exportation de GUELAGLOU Video.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **WrapLabel** | 35 | Texte d'aide qui revient a la ligne selon la largeur REELLE du panneau (18/12/2026). Avant, une largeur fixe (640) depassait le panneau sur certains ecrans : la fin des phrases etait coupee a droite. |
| méthode | `WrapLabel.__init__(self, *args, **kwargs)` | 39 | — |
| fonction | `load_json(path, default)` | 64 | — |
| fonction | `save_json(path, data)` | 72 | — |
| fonction | `human_size(n)` | 81 | — |
| fonction | `human_time(seconds)` | 89 | — |
| fonction | `safe_name(text)` | 98 | — |
| fonction | `parse_clock(text)` | 105 | « 1:23 », « 01:02:03 » ou « 83 » -> secondes (None si vide / invalide). |
| fonction | `destination_size(dest_id, src_w, src_h, state)` | 132 | Taille de sortie pour une destination, en tenant compte du ratio / de la resolution choisis. |
| fonction | `resolution_label(w, h)` | 152 | — |
| fonction | `make_jobs(app, state, folder, base)` | 161 | Liste des sorties (dicts pour moteur_export.run_job). Chaque sortie a un nom distinct et parlant. |
| fonction | `estimate_job(job, duration)` | 281 | — |
| **classe** | **ExportCenter** | 298 | — |
| méthode | `ExportCenter.__init__(self, app)` | 301 | — |
| méthode | `ExportCenter._detect(self)` | 342 | — |
| méthode | `ExportCenter._grab_frame(self)` | 349 | — |
| méthode | `ExportCenter.build(self)` | 363 | ---- construction |
| méthode | `ExportCenter.toggle_section(self, key, open_=None, save=True)` | 496 | ---- sections repliables et taille de la fenetre |
| méthode | `ExportCenter._update_fold_all(self)` | 519 | — |
| méthode | `ExportCenter.toggle_all_sections(self)` | 526 | — |
| méthode | `ExportCenter.toggle_window_size(self)` | 534 | — |
| méthode | `ExportCenter.scroll_to(self, card)` | 542 | — |
| méthode | `ExportCenter.row(self, parent, label, hint=None)` | 551 | — |
| méthode | `ExportCenter.set(self, key, value, refresh=True)` | 564 | — |
| méthode | `ExportCenter.select(self, parent, key, values, width=260, command=None, title=None)` | 569 | — |
| méthode | `ExportCenter.toggle(self, parent, key, command=None)` | 575 | — |
| méthode | `ExportCenter.chips(self, parent, key, options, more=None)` | 580 | Petites cases a cocher (plusieurs choix) : options = [(valeur, libelle)]. Les cases vont a la ligne quand la place manque (toutes restent visibles). more = autres choix proposes par « Autre langue… ». |
| méthode | `ExportCenter.build_content(self, b)` | 648 | — |
| méthode | `ExportCenter.refresh_range(self)` | 672 | — |
| méthode | `ExportCenter.content_changed(self, value)` | 678 | — |
| méthode | `ExportCenter.build_destinations(self, b)` | 692 | — |
| méthode | `ExportCenter.toggle_destination(self, dest)` | 707 | — |
| méthode | `ExportCenter.build_format(self, b)` | 720 | — |
| méthode | `ExportCenter.redraw_formats(self)` | 737 | — |
| méthode | `ExportCenter.choose_format(self, fmt)` | 753 | — |
| méthode | `ExportCenter.build_resolution(self, b)` | 762 | — |
| méthode | `ExportCenter.refresh_framing(self)` | 819 | — |
| méthode | `ExportCenter.pick_color(self, key)` | 835 | — |
| méthode | `ExportCenter.toggle_lock(self)` | 841 | — |
| méthode | `ExportCenter.size_typed(self, which)` | 845 | — |
| méthode | `ExportCenter.swap_size(self)` | 866 | — |
| méthode | `ExportCenter.original_size(self)` | 876 | — |
| méthode | `ExportCenter.build_quality(self, b)` | 887 | — |
| méthode | `ExportCenter.build_subtitles(self, b)` | 912 | — |
| méthode | `ExportCenter.build_audio(self, b)` | 929 | — |
| méthode | `ExportCenter.voice_text(self)` | 960 | Voix qui lira le doublage dans la langue de traduction (genre demande, ou l'autre s'il manque). |
| méthode | `ExportCenter.voice_genre_changed(self, value)` | 970 | — |
| méthode | `ExportCenter.build_advanced(self, b)` | 979 | — |
| méthode | `ExportCenter.build_location(self, b)` | 989 | — |
| méthode | `ExportCenter.browse(self)` | 1003 | — |
| méthode | `ExportCenter.set_default_folder(self)` | 1009 | — |
| méthode | `ExportCenter.save_pref(self, key, value)` | 1013 | — |
| méthode | `ExportCenter.profiles_menu(self)` | 1019 | ---- profils |
| méthode | `ExportCenter.reset_state(self)` | 1042 | — |
| méthode | `ExportCenter.rebuild(self)` | 1048 | — |
| méthode | `ExportCenter.jobs(self)` | 1056 | ---- calculs |
| méthode | `ExportCenter.refresh(self)` | 1059 | — |
| méthode | `ExportCenter.schedule_preview(self)` | 1141 | — |
| méthode | `ExportCenter._preview_geometry(self)` | 1150 | (source w, h, sortie w, h) de la premiere video exportee, ou None. |
| méthode | `ExportCenter.fit_zoom(self)` | 1159 | — |
| méthode | `ExportCenter._go_manual(self)` | 1166 | Passe en recadrage manuel en partant de ce que l'on voit (ajuste ou rempli). |
| méthode | `ExportCenter.sync_manual(self)` | 1178 | — |
| méthode | `ExportCenter.zoom_by(self, factor)` | 1190 | — |
| méthode | `ExportCenter.zoom_preset(self, which)` | 1196 | — |
| méthode | `ExportCenter.after_zoom(self)` | 1208 | — |
| méthode | `ExportCenter.schedule_summary(self)` | 1214 | — |
| méthode | `ExportCenter.wheel_zoom(self, event)` | 1219 | — |
| méthode | `ExportCenter.drag_start(self, event)` | 1222 | — |
| méthode | `ExportCenter.drag_move(self, event)` | 1226 | — |
| méthode | `ExportCenter.update_preview(self)` | 1259 | Apercu du rendu : meme cadrage, memes sous-titres que l'export (rendu_format + export_video). |
| méthode | `ExportCenter.start(self)` | 1322 | ---- lancement |
| méthode | `ExportCenter.preview_export(self)` | 1339 | ---- previsualisation de l'export (court extrait reel, lu dans le lecteur de Windows) |
| méthode | `ExportCenter._trial_poll(self)` | 1398 | — |
| méthode | `ExportCenter.close(self)` | 1438 | — |
| fonction | `vui_clock(seconds)` | 1448 | — |
| **classe** | **_SelectCard** | 1455 | — |
| méthode | `_SelectCard.__init__(self, master, center)` | 1458 | — |
| méthode | `_SelectCard._set(self, v)` | 1467 | — |
| méthode | `_SelectCard.frame(self, selected)` | 1471 | — |
| **classe** | **DestinationCard** | 1489 | — |
| méthode | `DestinationCard.__init__(self, master, center, entry)` | 1492 | — |
| méthode | `DestinationCard.click(self)` | 1496 | — |
| méthode | `DestinationCard.draw(self)` | 1499 | — |
| **classe** | **FormatCard** | 1521 | — |
| méthode | `FormatCard.__init__(self, master, center, fmt)` | 1524 | — |
| méthode | `FormatCard.click(self)` | 1528 | — |
| méthode | `FormatCard.draw(self)` | 1531 | — |
| **classe** | **QualityCard** | 1542 | — |
| méthode | `QualityCard.__init__(self, master, center, quality)` | 1545 | — |
| méthode | `QualityCard.click(self)` | 1549 | — |
| méthode | `QualityCard.draw(self)` | 1552 | — |
| fonction | `_recommended(self)` | 1576 | Niveau conseille selon la destination : reseaux sociaux -> Standard ; 4K et plus -> Tres haute ; sinon Haute. |
| **classe** | **SaveDialog** | 1598 | Confirme le dossier, les noms et l'espace disque ; regle les fichiers qui existent deja. |
| méthode | `SaveDialog.__init__(self, parent, center, jobs)` | 1601 | — |
| méthode | `SaveDialog.show(self)` | 1604 | — |
| **classe** | **ProgressModal** | 1720 | Exporte les sorties une par une dans un fil separe ; la fenetre suit la progression reelle du moteur. |
| méthode | `ProgressModal.__init__(self, app, jobs, open_folder)` | 1723 | — |
| méthode | `ProgressModal.predicted_steps(self, job)` | 1739 | — |
| méthode | `ProgressModal.run(self)` | 1762 | — |
| méthode | `ProgressModal._make_thumb(self)` | 1805 | — |
| méthode | `ProgressModal._show_thumb(self)` | 1817 | — |
| méthode | `ProgressModal.worker(self)` | 1825 | — |
| méthode | `ProgressModal.poll(self)` | 1844 | — |
| méthode | `ProgressModal.estimate_fraction(self, step, fraction)` | 1876 | Progression d'une sortie : chaque etape a un poids (l'encodage pese le plus). |
| méthode | `ProgressModal.update_view(self)` | 1888 | — |
| méthode | `ProgressModal.draw_bar(self, canvas, fraction, gradient=False)` | 1927 | — |
| méthode | `ProgressModal.draw_steps(self)` | 1940 | — |
| méthode | `ProgressModal.rotate_message(self)` | 1963 | — |
| méthode | `ProgressModal.toggle_pause(self)` | 1973 | — |
| méthode | `ProgressModal.ask_cancel(self)` | 1982 | — |
| méthode | `ProgressModal.minimize(self)` | 1992 | Cache la fenetre ; une pastille dans GUELAGLOU Video montre le pourcentage et la rouvre. |
| méthode | `ProgressModal.restore(self)` | 2005 | — |
| méthode | `ProgressModal.finish(self)` | 2017 | — |
| **classe** | **SuccessModal** | 2042 | — |
| méthode | `SuccessModal.__init__(self, app, results, failures, jobs, open_folder, elapsed, cancelled=False)` | 2043 | — |
| méthode | `SuccessModal.show(self)` | 2048 | — |
| méthode | `SuccessModal.thumbnail(self, result)` | 2145 | — |
| méthode | `SuccessModal.animate_check(self)` | 2166 | Cercle qui se dessine, puis la coche (environ 650 ms). |
| méthode | `SuccessModal.confetti(self)` | 2198 | Confettis discrets sur le fond voile (2,5 s). |
| méthode | `SuccessModal.open_file(self, path)` | 2230 | — |
| méthode | `SuccessModal.show_in_folder(self, path, quiet=False)` | 2237 | — |
| méthode | `SuccessModal.copy_path(self, path)` | 2244 | — |
| méthode | `SuccessModal.new_export(self)` | 2249 | — |
| méthode | `SuccessModal.retry(self)` | 2253 | — |
| fonction | `open_center(app)` | 2259 | Point d'entree (bouton « Exporter ma vidéo » de GUELAGLOU Video). |

### `video-locale/doublage.py`

```text
GUIDE -- doublage vocal de la video enregistree (Phase 5.10).
 - VOIX : Kokoro-82M (en fr es it pt hi zh, la voix la plus naturelle), sinon Piper (models/voices), sinon Meta MMS
   (langues africaines). Voix d'HOMME ou de FEMME : reglage commun de voix_genre.py (Phase 1, 18/12/2026) ;
   les noms des voix Kokoro pour chaque genre sont dans voix_genre.KOKORO.
 - build_track() : fabrique la piste de voix traduite, chaque phrase placee a son moment.
   Une phrase trop longue pour sa place est dite plus vite (jusqu'a MAX_SPEED), sinon raccourcie en fondu.
 - DubTrack.mix() : melange la voix traduite et le son d'origine (garde en fond, remplace, ensemble)
   ou, mode « musique » (Phase 2), remplace seulement la VOIX d'origine : pendant chaque phrase doublee, le son
   d'origine laisse la place a la musique et aux bruits seuls (separation Demucs, separation_voix.py).
Licences : Kokoro-82M Apache-2.0, kokoro-onnx MIT, espeak-ng GPL-3.0 ; Piper GPL-3.0 ; MMS CC-BY-NC-4.0 ;
           Demucs MIT.
```

*Doublage : synthese des phrases traduites et piste audio calee sur la video.*

Réglages : `RATE` (l. 26) — frequence de la piste finale (celle du son AAC exporte) ; `MAX_SPEED` (l. 27) — acceleration maximale d'une phrase trop longue ; `DUCK` (l. 28) — volume du son d'origine pendant la voix (mode « garder en fond ») ; `FADE` (l. 29) — secondes de transition du volume ; `ENSEMBLE` (l. 40) — volume du son d'origine pendant la voix (mode « ensemble » : a peine baisse)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `kokoro_installed()` | 43 | — |
| fonction | `resample(samples, rate, target=RATE)` | 47 | Change la frequence d'echantillonnage (interpolation lineaire, suffisante pour la voix). |
| fonction | `wav_to_array(data)` | 56 | — |
| **classe** | **Voices** | 65 | Choisit et utilise la meilleure voix locale pour une langue, dans le genre choisi (homme / femme). |
| méthode | `Voices.__init__(self, genre=None, variant=0)` | 68 | — |
| méthode | `Voices.engine(self, language)` | 75 | — |
| méthode | `Voices.obtained(self, language)` | 92 | Genre de la voix qui sera vraiment utilisee (None si inconnu). |
| méthode | `Voices.describe(self, language)` | 101 | — |
| méthode | `Voices.synth(self, text, language, speed=1.0)` | 108 | Voix de la phrase : (echantillons float32 mono, frequence). |
| **classe** | **SpeakerVoices** | 145 | Phase 3 (24/12/2026) : une voix par personne qui parle. Chaque phrase porte « locuteur » (numero) et « locuteur_genre » (homme / femme, devine ou corrige) ; la 1re personne d'un genre prend la voix habituelle de ce genre, la 2e une autre voix du meme genre si Kokoro en a une (voix_genre.KOKORO_AUTRES), etc. Phrase… |
| méthode | `SpeakerVoices.__init__(self, items)` | 152 | — |
| méthode | `SpeakerVoices.for_item(self, item)` | 168 | — |
| méthode | `SpeakerVoices.remember(self, voices)` | 174 | Garde les modeles charges par une voix pour les autres personnes. |
| méthode | `SpeakerVoices.engine(self, language)` | 179 | — |
| méthode | `SpeakerVoices.synth(self, text, language, speed=1.0)` | 182 | — |
| **classe** | **TimbreKeeper** | 186 | Phase 4 (26/12/2026) : garder la voix d'origine. Pour chaque personne (« locuteur » des phrases, Phase 3), empreinte du timbre calculee sur sa voix dans la video (moteur-local/timbre_voix.py, OpenVoice V2) ; chaque phrase doublee est ensuite redite avec ce timbre. Sans personnes trouvees, toute la video compte pour… |
| méthode | `TimbreKeeper.__init__(self, video, items, progress=None, cancel=None)` | 192 | — |
| méthode | `TimbreKeeper.chatterbox_all(self, ordered, language, duration, progress=None, cancel=None)` | 228 | Phase 4 bis : toutes les phrases dites d'un coup par Chatterbox avec la voix de leur personne. Renvoie {index de la phrase: (echantillons, frequence)} (phrases sans voix de reference : absentes). |
| méthode | `TimbreKeeper.apply(self, item, samples, rate)` | 263 | Phrase redite avec le timbre de sa personne ; inchangee si la personne n'a pas d'empreinte. |
| **classe** | **DubTrack** | 271 | Piste de voix traduite : liste de (debut en echantillons, echantillons) a RATE Hz. |
| méthode | `DubTrack.__init__(self, segments, mode, background=None)` | 274 | — |
| méthode | `DubTrack.voice(self, start, count)` | 280 | Voix traduite entre start et start+count (echantillons). |
| méthode | `DubTrack.original_gain(self, start, count)` | 291 | Volume du son d'origine : 1 hors des phrases, DUCK (ou 0) pendant, avec des fondus. Mode « musique » : 0 pendant les phrases (la musique seule prend le relais, voir mix()). |
| méthode | `DubTrack.mix(self, original, start)` | 308 | original : tableau (canaux, n) float32 au temps start (echantillons). Renvoie le melange. |
| fonction | `build_track(items, language, mode='fond', duration=None, progress=None, cancel=None, voices=None, background=None, video=None)` | 321 | Synthese de toutes les phrases traduites et placement dans le temps. background : piste musique sans voix (mode « musique », voir prepare_background()). video : video d'origine ; avec le reglage « Doublage avec la voix d'origine » (Phase 4), chaque phrase prend le timbre de la personne qui la dit (TimbreKeeper). La… |
| fonction | `prepare_background(video, track=0, start=None, end=None, progress=None, cancel=None)` | 414 | Mode « musique » : separe la voix de la musique (Demucs) pour le passage a doubler. Renvoie un objet separation_voix.Background (lu par DubTrack.mix). Leve une erreur claire si Demucs n'est pas installe. |

### `video-locale/doublage_site.py`

```text
GUIDE -- apprendre des doublages proposes par un site (YouTube...) pour une video lue a partir d'un lien.
 - DubListener : en arriere-plan, ecoute la piste son DOUBLEE dans la langue cible (recue comme la lecture en ligne,
   dans le dossier temporaire efface a la fermeture) et la transcrit avec Whisper, 30 s par 30 s, sans gener la
   lecture (pause entre deux passages ; desactive sur les petits ordinateurs).
 - pairs(items, cues, ...) : rapproche chaque phrase reconnue de ce que dit le doublage AU MEME MOMENT et ne garde
   que les paires sures : texte assez long, longueur proche de la traduction GUELAGLOU, et des mots en commun avec
   elle (sinon le doublage dit autre chose a cet instant : rien n'est appris).
 - Doublage marque « automatique » par le site : affiche pour comparaison, jamais appris.
```

*Apprentissage a partir des doublages proposes par les sites.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `words(text)` | 21 | — |
| fonction | `best_model(fallback)` | 28 | Pour ecouter un doublage (en arriere-plan, sans urgence) : le meilleur Whisper deja installe sur la carte NVIDIA (large-v3-turbo de GUELAGLOU Direct, sinon small) ; a defaut, celui du lecteur. |
| **classe** | **DubListener** | 47 | Transcrit la piste doublee ; envoie les morceaux reconnus a l'application (events.put(("dub", cues))). |
| méthode | `DubListener.__init__(self, link, track, language, duration, model_name, beam, events, token, log, tools)` | 50 | tools : (load_tools, open_media, read_audio) du lecteur (memes modeles deja charges). |
| méthode | `DubListener.run(self)` | 59 | — |
| fonction | `pairs(items, cues, assign)` | 86 | [(item, texte du doublage, sur ?)] ; sur = paire assez fiable pour etre apprise. |

### `video-locale/export_video.py`

```text
GUIDE -- Phase 5 : enregistrer une video traduite avec sous-titres incrustes (+ .srt / .ass).
 - STYLES        : les 5 styles proposes (Classique, Bilingue, Reseaux sociaux, Bandeau, Minimal).
                   Chaque reglage est explique dans DEFAUT. Les styles perso sont dans styles_perso.json.
 - build_cues()  : transforme les phrases traduites en sous-titres a l'ecran (lignes, groupes de mots).
 - SubtitleRenderer.overlay() : dessine un sous-titre (Pillow) en image transparente.
 - export_video(): decode la video (PyAV), incruste les sous-titres, encode avec la carte graphique
                   (NVIDIA h264_nvenc, AMD h264_amf, Windows h264_mf) ou l'encodeur mpeg4 de FFmpeg
                   en secours. Le son d'origine est recopie sans perte. La video d'origine n'est jamais modifiee.
 - write_srt() / write_ass() : fichiers de sous-titres.
Licences : Pillow (MIT-CMU), PyAV (BSD-3) ; libx264 (GPL) n'est PAS utilise.
```

*Export video de Polyglot Video : sous-titres incrustes, styles, formats vertical / horizontal.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `full_style(style)` | 70 | Style complet (les reglages absents prennent la valeur de DEFAUT). |
| fonction | `load_styles()` | 77 | Styles proposes + styles enregistres par l'utilisateur. |
| fonction | `save_custom_style(name, style)` | 88 | Enregistre un style perso dans styles_perso.json (a cote du programme). |
| fonction | `available_fonts()` | 98 | Polices .ttf/.ttc presentes dans Windows (pour la liste de choix). |
| fonction | `find_font(name, language=None)` | 106 | Chemin de la police : police choisie, sinon police adaptee a l'ecriture, sinon une police presente. |
| fonction | `is_vertical(width, height)` | 125 | — |
| fonction | `wrap(text, max_chars, no_space=False)` | 129 | Coupe un texte en lignes d'au plus max_chars caracteres, sans couper les mots. |
| fonction | `balance(lines, max_chars, no_space=False)` | 145 | Deux lignes de longueur proche (plus agreable a lire qu'une longue + une courte). |
| fonction | `build_cues(items, style, width, height, target=None, language=None)` | 158 | Transforme les phrases en sous-titres a l'ecran : [{start, end, lines, original_lines, words}]. Une phrase trop longue pour max_lines est repartie dans le temps, au prorata du nombre de caracteres. Style Reseaux sociaux : groupes de 2 a 4 mots, avec le minutage estime de chaque mot. |
| fonction | `cue_at(cues, t)` | 211 | Sous-titre affiche au temps t (ou None). |
| fonction | `hex_rgb(value)` | 221 | — |
| **classe** | **SubtitleRenderer** | 226 | Dessine les sous-titres pour une taille de video donnee. Les images sont gardees en cache : chaque sous-titre (et chaque mot surligne) n'est dessine qu'une fois. |
| méthode | `SubtitleRenderer.__init__(self, style, width, height, target=None, language=None, margins=None)` | 230 | — |
| méthode | `SubtitleRenderer._y(self, block_height)` | 246 | — |
| méthode | `SubtitleRenderer.overlay(self, cue, word_index=None)` | 265 | Image RGBA (numpy) du sous-titre et sa position (x, y). Cache par (sous-titre, mot surligne). |
| méthode | `SubtitleRenderer._draw(self, cue, word_index, shrink=1.0)` | 274 | — |
| méthode | `SubtitleRenderer._apply_gradient(self, layer, rows, boxes, heights, widths, block_w, y, gap, cue, word_index)` | 349 | Degrade sur le remplissage du texte traduit (le contour garde sa couleur ; le mot prononce aussi). |
| méthode | `SubtitleRenderer.compose(self, frame, cue, t)` | 393 | Incruste le sous-titre dans une image RGB numpy (modifiee sur place). |
| fonction | `preview(frame, items, style, t, target=None, language=None)` | 409 | Image PIL d'apercu : l'image de la video au temps t avec le sous-titre du style choisi. Si aucun sous-titre n'est affiche a ce moment, la phrase la plus proche est montree. |
| fonction | `srt_time(seconds)` | 428 | — |
| fonction | `write_srt(path, items, bilingual=False)` | 433 | Fichier .srt (traduction ; avec bilingual, l'original au-dessus). |
| fonction | `ass_color(value, opacity=100)` | 444 | Couleur au format ASS : &HAABBGGRR (AA = transparence). |
| fonction | `ass_time(seconds)` | 450 | — |
| fonction | `write_ass(path, items, style, width, height, target=None, language=None)` | 455 | Fichier .ass avec le style choisi (lisible par VLC, mpv, Aegisub, CapCut...). |
| fonction | `pick_encoder(width, height, fps)` | 508 | Premier encodeur qui fonctionne vraiment sur ce PC (essai sur 3 images en memoire). |
| fonction | `output_path(video, target, suffix='.mp4')` | 535 | video.traduit-fr.mp4 (sans ecraser un fichier existant : (2), (3)...). Video en ligne (.lien) : le fichier est cree dans Videos\GUELAGLOU (pas a cote du petit fichier .lien). |
| fonction | `rotation_of(frame, stream)` | 551 | Rotation a appliquer (videos de telephone filmees debout, stockees couchees). |
| fonction | `_encode_mix(av, aout, out, track, original, position)` | 562 | Melange un morceau de son d'origine (canaux, n) avec la voix traduite et l'encode. Renvoie la position suivante. |
| fonction | `export_video(video, items, style, target, language, destination, progress=None, cancel=None, dub=None)` | 574 | Enregistre une nouvelle video MP4 avec les sous-titres incrustes. progress(fraction, texte) est appele regulierement ; cancel (threading.Event) arrete proprement. dub = {"mode": "fond" \| "remplacer" \| "ensemble" \| "musique"} ajoute la voix traduite (doublage.py) ; None = son d'origine copie. Renvoie (chemin, encodeur… |
| fonction | `grab_frame(video, t)` | 729 | Image RGB (numpy) de la video au temps t, redressee si besoin (pour l'apercu). |

### `video-locale/fenetre_export.py`

```text
GUIDE -- Phase 5 : fenetre « Enregistrer la video traduite » de GUELAGLOU Video.
 - Onglet Style : choix du style, reglages (police, taille, couleurs, contour, ombre, fond, position,
   caracteres par ligne...), enregistrement de ses propres styles.
 - Onglet Texte des sous-titres : correction de l'original et de la traduction avant l'export
   (double-clic sur une ligne). Les corrections sont aussi gardees dans le lecteur.
 - Apercu : vraie image de la video avec le sous-titre dessine exactement comme dans l'export.
 - Bas : choix des fichiers (MP4 incruste, .srt, .ass), barre de progression, Annuler.
Le travail lourd est dans export_video.py ; cette fenetre ne fait que l'interface.
```

*Fenetre d'export video (Tkinter).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **ExportWindow** | 50 | Fenetre « Aperçu de la traduction » de GUELAGLOU Video (style, texte des sous-titres, enregistrement rapide). app = la fenetre principale (App) : on y lit la video, les phrases, les langues. Interface aux composants GUELAGLOU (glou_ui) : cartes arrondies, onglets, curseurs, interrupteurs, pastilles. |
| méthode | `ExportWindow.__init__(self, master, app, video, items, language, target, duration, start_time=0.0)` | 55 | — |
| méthode | `ExportWindow.build(self)` | 84 | ---------------------------------------------------------------- construction |
| méthode | `ExportWindow.show_tab(self)` | 142 | — |
| méthode | `ExportWindow.build_bottom(self, outer)` | 147 | — |
| méthode | `ExportWindow.voice_text(self)` | 201 | — |
| méthode | `ExportWindow.voice_genre_changed(self, value)` | 208 | — |
| méthode | `ExportWindow.draw_progress(self, value=None)` | 217 | — |
| méthode | `ExportWindow.build_style_tab(self, tab)` | 231 | — |
| méthode | `ExportWindow.build_gradient_presets(self, holder)` | 295 | Pastilles de degrades tout faits : un clic met les deux couleurs et active le degrade. |
| méthode | `ExportWindow.gradient_pill(w, h, c1, c2, t)` | 310 | — |
| méthode | `ExportWindow.use_gradient(self, c1, c2)` | 321 | — |
| méthode | `ExportWindow.show_value(self, key)` | 329 | — |
| méthode | `ExportWindow.paint_swatch(self, key)` | 337 | — |
| méthode | `ExportWindow.build_text_tab(self, tab)` | 345 | — |
| méthode | `ExportWindow.load_style(self, name)` | 365 | ---------------------------------------------------------------- styles |
| méthode | `ExportWindow.read_settings(self)` | 377 | Lit les reglages de l'ecran dans self.style (une valeur en cours de frappe est ignoree). |
| méthode | `ExportWindow.changed(self)` | 393 | — |
| méthode | `ExportWindow.pick_color(self, key)` | 397 | — |
| méthode | `ExportWindow.reset_color(self, key)` | 407 | Remet une seule couleur a sa valeur de base (celle du style choisi), sans toucher au reste. |
| méthode | `ExportWindow.save_style(self)` | 417 | — |
| méthode | `ExportWindow.slider_moved(self)` | 430 | ---------------------------------------------------------------- apercu ---------------------------------------------------------------- lecture dans l'apercu |
| méthode | `ExportWindow.toggle_play(self)` | 436 | — |
| méthode | `ExportWindow.start_play(self, t)` | 442 | Lit la video a partir de t : un fil decode les images a la taille de l'apercu, les sous-titres sont dessines avec le style en cours (changer un reglage pendant la lecture se voit tout de suite). Le son vient de la fenetre principale de GUELAGLOU (son d'origine et doublage selon ses reglages). |
| méthode | `ExportWindow.stop_play(self, keep_button=False)` | 471 | — |
| méthode | `ExportWindow._clock(self)` | 484 | — |
| méthode | `ExportWindow._decode(self, t, box_w, box_h, stop, frames)` | 493 | — |
| méthode | `ExportWindow._play_tick(self)` | 530 | — |
| méthode | `ExportWindow.first_time(self, t)` | 574 | — |
| méthode | `ExportWindow.step(self, delta)` | 579 | — |
| méthode | `ExportWindow.apply_and_close(self)` | 591 | — |
| méthode | `ExportWindow.remember_style(self)` | 598 | Garde le style en cours (tous les reglages de cette fenetre) pour l'export de « Exporter ma vidéo », et l'applique tout de suite aux sous-titres de la fenetre principale. |
| méthode | `ExportWindow.schedule_preview(self, new_frame=False)` | 620 | — |
| méthode | `ExportWindow.refresh_preview(self)` | 633 | — |
| méthode | `ExportWindow.fill_table(self)` | 657 | ---------------------------------------------------------------- texte |
| méthode | `ExportWindow.table_selected(self, _event=None)` | 664 | — |
| méthode | `ExportWindow.edit_line(self, _event=None)` | 670 | — |
| méthode | `ExportWindow.save_corrections(self)` | 704 | Les corrections sont aussi visibles dans le lecteur et gardees dans le cache de la video. |
| méthode | `ExportWindow.start_export(self)` | 714 | ---------------------------------------------------------------- export |
| méthode | `ExportWindow.run_export(self, style, items, dub=None, wants=None)` | 734 | — |
| méthode | `ExportWindow.poll(self)` | 770 | — |
| méthode | `ExportWindow.cancel_export(self)` | 815 | — |
| méthode | `ExportWindow.close(self)` | 819 | — |

### `video-locale/glou_apparence.py`

```text
GUIDE -- fenetre « Apparence » de GUELAGLOU (remplace l'ancienne ; l'ancienne reste dans glou_theme.py en secours).
 - AppearanceDialog : mode Clair / Sombre / Automatique (selecteur segmente), grille adaptative de cartes
   de palettes (apercu miniature de l'interface, pastilles, coche, survol anime), import / export JSON,
   restauration par defaut, palettes personnelles (modifier, dupliquer, exporter, supprimer).
 - ThemeEditor : « Créer mon thème » -> 12 couleurs modifiables (EDITABLE de glou_theme), pour le mode
   sombre et pour le mode clair, apercu en temps reel et verification de lisibilite.
 - ColorPicker : selecteur de couleurs (carre teinte/saturation, HEX, RVB, TSL, pipette, historique, favoris).
```

*Fenetres Apparence, Créer mon thème et sélecteur de couleurs de GUELAGLOU.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `preview_pil(t, w, h, radius=10)` | 21 | Miniature de l'interface GUELAGLOU Video dessinee avec les couleurs t (image PIL RGBA). |
| **classe** | **PaletteCard** | 69 | Carte selectionnable : apercu de l'interface, nom, pastilles, coche ; actions au survol. |
| méthode | `PaletteCard.__init__(self, master, dialog, name)` | 74 | — |
| méthode | `PaletteCard.selected(self)` | 91 | — |
| méthode | `PaletteCard._animate_hover(self, target)` | 94 | — |
| méthode | `PaletteCard.pop(self)` | 102 | Petite animation de la coche quand la carte devient selectionnee. |
| méthode | `PaletteCard.draw(self)` | 109 | — |
| méthode | `PaletteCard._click(self, event)` | 180 | — |
| **classe** | **NewThemeCard** | 189 | Carte « Créer mon thème » (bordure en pointilles). |
| méthode | `NewThemeCard.__init__(self, master, command)` | 192 | — |
| méthode | `NewThemeCard._set(self, v)` | 201 | — |
| méthode | `NewThemeCard.draw(self)` | 205 | — |
| **classe** | **AppearanceDialog** | 223 | Fenetre « Apparence » : mode, palettes (fournies et personnelles), themes JSON. |
| méthode | `AppearanceDialog.__init__(self, root)` | 228 | — |
| méthode | `AppearanceDialog.info(self, name)` | 314 | (couleurs de l'apercu, 5 teintes, personnelle ?) d'une palette, gardees en memoire. |
| méthode | `AppearanceDialog.build_cards(self)` | 323 | ---- construction |
| méthode | `AppearanceDialog.relayout(self, force=False)` | 350 | — |
| méthode | `AppearanceDialog.choose(self, name)` | 379 | ---- actions |
| méthode | `AppearanceDialog._flash(self)` | 392 | Animation de changement de theme : la fenetre s'adoucit puis revient (220 ms). |
| méthode | `AppearanceDialog.mode_changed(self)` | 402 | — |
| méthode | `AppearanceDialog.update_hint(self)` | 412 | — |
| méthode | `AppearanceDialog.retheme(self, t)` | 418 | — |
| méthode | `AppearanceDialog.card_action(self, name, action)` | 436 | — |
| méthode | `AppearanceDialog.open_editor(self, name)` | 457 | — |
| méthode | `AppearanceDialog.export_current(self)` | 460 | — |
| méthode | `AppearanceDialog.export(self, name)` | 463 | — |
| méthode | `AppearanceDialog.import_file(self)` | 478 | — |
| méthode | `AppearanceDialog.reset(self)` | 496 | — |
| méthode | `AppearanceDialog.close(self)` | 506 | — |
| **classe** | **ThemeEditor** | 516 | Creation / modification d'une palette personnelle (12 couleurs, mode sombre et clair). |
| méthode | `ThemeEditor.__init__(self, dialog, name=None)` | 519 | — |
| méthode | `ThemeEditor.preview_tokens(self, mode=None)` | 615 | — |
| méthode | `ThemeEditor.refresh(self)` | 618 | — |
| méthode | `ThemeEditor.change_base(self)` | 642 | — |
| méthode | `ThemeEditor.pick(self, key)` | 649 | — |
| méthode | `ThemeEditor.reset_role(self, key)` | 666 | — |
| méthode | `ThemeEditor.save(self, apply_now)` | 670 | — |
| fonction | `_hex(r, g, b)` | 706 | — |
| **classe** | **ColorPicker** | 722 | Selecteur de couleurs : carre saturation / luminosite, barre de teinte, HEX, RVB, TSL, pipette (n'importe quel point de l'ecran), historique et favoris (gardes dans glou_theme.json). |
| méthode | `ColorPicker.__init__(self, parent, color='#6D5BA6', title='Couleur', on_change=None)` | 728 | — |
| méthode | `ColorPicker.color(self)` | 814 | ---- dessin |
| méthode | `ColorPicker._draw_square(self)` | 818 | — |
| méthode | `ColorPicker._draw_hue_bar(self)` | 837 | — |
| méthode | `ColorPicker._draw_hue_marker(self)` | 849 | — |
| méthode | `ColorPicker._draw_rows(self)` | 856 | — |
| méthode | `ColorPicker._palette_changed(self, name)` | 881 | — |
| méthode | `ColorPicker._draw_palette(self)` | 885 | — |
| méthode | `ColorPicker.update(self, from_typing=None)` | 900 | — |
| méthode | `ColorPicker._square_click(self, event)` | 926 | ---- interactions |
| méthode | `ColorPicker._hue_click(self, event)` | 932 | — |
| méthode | `ColorPicker.set_hex(self, color)` | 936 | — |
| méthode | `ColorPicker._typed(self, key)` | 941 | — |
| méthode | `ColorPicker.pipette(self)` | 967 | Fige l'ecran, puis un clic prend la couleur du point vise (Echap pour annuler). |
| méthode | `ColorPicker.add_favorite(self)` | 1017 | — |
| méthode | `ColorPicker.remove_favorite(self, color)` | 1024 | — |
| méthode | `ColorPicker.ok(self)` | 1029 | — |
| méthode | `ColorPicker.cancel(self)` | 1035 | — |
| méthode | `ColorPicker.show(self)` | 1039 | — |

### `video-locale/glou_theme.py`

```text
GUIDE -- apparence de GUELAGLOU : palettes, mode sombre / clair, application aux fenetres Tkinter.
 - PALETTES : les 10 palettes proposees a l'utilisateur (5 teintes, de la plus foncee a la plus claire).
   Ajouter une palette = ajouter une ligne ici ; elle apparait toute seule dans le choix.
 - tokens(palette, mode) : calcule les couleurs de l'interface (fond, cartes, texte, accent...) en
   garantissant un texte lisible (contraste >= 4,5:1, norme WCAG AA).
 - Le choix est garde dans glou_theme.json (dossier principal) et partage par toutes les fenetres.
 - apply(root) : applique le theme a ttk et aux widgets enregistres avec paint() ; instantane.
 - ThemeDialog : fenetre « Apparence » (glou_apparence.py ; l'ancienne fenetre reste en secours).
 - Mode « auto » : suit le mode clair / sombre de Windows (verifie toutes les 2 secondes).
 - Palettes personnelles (« Creer mon theme ») : glou_themes_perso.json, avec des couleurs
   remplacees role par role (EDITABLE) pour le mode sombre et pour le mode clair.
 - Toutes les fenetres GUELAGLOU (meme dans d'autres programmes) suivent un changement en 2 secondes
   environ : elles surveillent glou_theme.json.
```

*Theme de GUELAGLOU (palettes, sombre / clair / auto, themes personnels) pour Tkinter.*

Réglages : `FONT` (l. 24) — police de secours (les roles typographiques sont dans glou_ui.py) ; `BUILTIN` (l. 52) — palettes fournies (ne peuvent pas etre supprimees) ; `ORIGINAL_10` (l. 53) — les 10 palettes d'origine

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `rgb(color)` | 64 | — |
| fonction | `hexa(r, g, b)` | 69 | — |
| fonction | `mix(a, b, t)` | 73 | Melange a et b (t = part de b, 0 a 1). |
| fonction | `luminance(color)` | 79 | — |
| fonction | `contrast(a, b)` | 86 | — |
| fonction | `readable(color, background, ratio=4.5, toward=None)` | 91 | Eclaircit ou fonce color (vers toward, sinon blanc/noir) jusqu'a un contraste suffisant. |
| fonction | `chroma(color)` | 103 | Intensite de la couleur (0 = gris) : sert a choisir l'accent. |
| fonction | `at_luminance(color, target)` | 109 | Meme teinte, assombrie (vers le noir) ou eclaircie (vers le blanc) jusqu'a la luminance voulue. |
| fonction | `system_mode()` | 122 | Mode de Windows pour les applications ('clair' ou 'sombre'). Hors Windows : 'sombre'. |
| fonction | `effective_mode(mode)` | 133 | — |
| fonction | `tokens(palette=None, mode=None, preview=None)` | 137 | Couleurs de l'interface pour une palette et un mode ('sombre', 'clair' ou 'auto'). t["mode"] est toujours le mode reellement affiche ('sombre' ou 'clair') ; t["mode_choisi"] le choix. preview = {"tones": [...], "overrides": {...}} : apercu d'un theme pas encore enregistre (editeur). |
| fonction | `text_on(color)` | 215 | Blanc ou presque noir : le plus lisible sur color. |
| fonction | `_is_hex(value)` | 220 | — |
| fonction | `check_readability(t)` | 230 | Liste des problemes de lisibilite (pour l'editeur de theme) : [(texte, ratio)]. |
| fonction | `_read_json(path)` | 246 | — |
| fonction | `_write_json(path, data)` | 254 | Ecriture atomique (fichier temporaire puis remplacement) : pas de fichier a moitie ecrit. |
| fonction | `load_prefs()` | 265 | Preferences d'apparence. Les anciens fichiers ({"palette", "mode"}) restent valables. |
| fonction | `save_prefs(palette=None, mode=None, **extra)` | 277 | Enregistre la palette et le mode ; les autres cles (historique, favoris...) sont conservees. |
| fonction | `reset_prefs()` | 288 | Apparence par defaut (Nuit corail, sombre). Les palettes personnelles ne sont pas effacees. |
| fonction | `custom_palettes()` | 297 | — |
| fonction | `all_palettes()` | 304 | Palettes fournies puis palettes personnelles : {nom: [5 teintes]}. |
| fonction | `is_custom(name)` | 312 | — |
| fonction | `unique_name(name)` | 316 | — |
| fonction | `save_custom(name, tones, overrides, base=None, old_name=None)` | 325 | Cree ou modifie une palette personnelle. Renvoie le nom enregistre (ou None si refuse). |
| fonction | `delete_custom(name)` | 344 | Supprime une palette personnelle (jamais une palette fournie). |
| fonction | `duplicate(name)` | 357 | Copie une palette (fournie ou personnelle) en palette personnelle modifiable. |
| fonction | `export_theme(name, path)` | 366 | — |
| fonction | `import_theme(path)` | 374 | Importe un theme exporte par GUELAGLOU. Renvoie le nom enregistre ; ValueError si le fichier n'est pas valable. |
| fonction | `paint(widget, **roles)` | 392 | Colore un widget tk avec des roles du theme, ex. paint(label, bg="surface", fg="muted"). Le widget sera repeint tout seul au prochain changement de palette. |
| fonction | `_paint_one(widget, roles, t)` | 400 | — |
| fonction | `current()` | 407 | Theme affiche en ce moment (dernier apply), sinon celui des preferences. |
| fonction | `on_change(callback)` | 412 | — |
| fonction | `_signature()` | 416 | Ce qui decide du theme affiche : sert a voir si une autre fenetre GUELAGLOU l'a change. |
| fonction | `_watch(root)` | 426 | Toutes les 2 s : suit le mode de Windows (mode auto) et les changements faits par une autre fenetre. |
| fonction | `apply(root, palette=None, mode=None)` | 438 | Applique le theme a toute l'application (styles ttk + widgets peints + ecouteurs). Sans palette/mode : celui des preferences (et la fenetre suit ensuite les changements). |
| fonction | `logo_pil(size=34, t=None)` | 543 | Logo GUELAGLOU (image PIL RGBA) : carre arrondi en degrade accent -> accent2 avec un G. |
| fonction | `logo_image(size=34, t=None)` | 575 | Logo GUELAGLOU pour Tkinter (PhotoImage). |
| fonction | `ThemeDialog(root)` | 581 | Fenetre « Apparence ». Nouvelle fenetre (glou_apparence.py) ; l'ancienne en secours. |
| **classe** | **ThemeDialogClassique** | 592 | Ancienne fenetre « Apparence » (gardee en secours) : sombre / clair et choix de la palette. |
| méthode | `ThemeDialogClassique.__init__(self, root)` | 595 | — |
| méthode | `ThemeDialogClassique.choose(self, name)` | 633 | — |
| méthode | `ThemeDialogClassique.refresh(self, t)` | 638 | — |

### `video-locale/glou_ui.py`

```text
GUIDE -- composants graphiques modernes de GUELAGLOU (Tkinter + Pillow, aucune dependance nouvelle).
 Tout suit la palette active (glou_theme) et se repeint tout seul quand elle change.
 - Polices : roles typographiques (title, section, card, label, body, small, button, badge, mono)
   -> font("title"), avec Segoe UI Variable si Windows 11 l'a, sinon Segoe UI.
 - S(widget, px) : convertit des pixels « 100 % » en pixels reels (mises a l'echelle 125 %, 150 %...).
 - icon(nom, taille, couleur) : icones vectorielles dessinees au trait (style Lucide, 24 x 24).
 - Button, Toggle, Segmented, Card, ScrollArea, Scrollbar, Tooltip, Badge : composants.
 - toast(root, texte) : notification discrete ; message(...) : fenetre de dialogue moderne.
 - Les animations durent 150 a 250 ms (after() de Tkinter, l'interface reste fluide).
```

*Composants d'interface modernes pour GUELAGLOU (Tkinter).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `S(widget, px)` | 23 | Pixels a 100 % -> pixels reels pour l'ecran (Windows : 125 %, 150 %, 200 %...). |
| fonction | `_pick_families(root)` | 44 | — |
| fonction | `init_fonts(root)` | 70 | Cree (ou met a jour) les polices nommees GLOU_* pour la fenetre racine. |
| fonction | `measure_font(f)` | 101 | Objet police capable de mesurer un texte (sans creer une nouvelle police Tk a chaque fois). |
| fonction | `font(role)` | 106 | Police nommee d'un role (init_fonts doit avoir ete appele, sinon police de secours). |
| fonction | `style_ttk(root, style, t)` | 111 | Appele par glou_theme.apply : polices et details ttk modernes (champs, barres de defilement...). |
| fonction | `_cache_put(key, value)` | 150 | — |
| fonction | `rounded_pil(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color='#000000', shadow_alpha=0.28, gradient=None)` | 158 | Rectangle arrondi anticrenele (image PIL RGBA). shadow = flou de l'ombre en px ; gradient = (c1, c2). |
| fonction | `rounded_pil_large(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color='#000000', shadow_alpha=0.28)` | 196 | Meme rendu que rounded_pil pour les GRANDES cartes, 50 a 100 fois plus vite : on dessine une petite carte (coins + ombre), puis on l'etire en « 9 morceaux » (coins gardes, bords et centre etires). |
| fonction | `rounded(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color='#000000', shadow_alpha=0.28, gradient=None)` | 223 | Meme chose en PhotoImage pour Tkinter (gardee en cache). |
| fonction | `keyed(w, h, radius, fill, outline, width, key, edge)` | 235 | Rectangle arrondi pour une fenetre a couleur transparente (key) : les bords anticrenelees sont melanges a edge (la couleur qui sera derriere) au lieu de key, ce qui evite le halo sombre. |
| fonction | `_rgba(color, alpha=255)` | 251 | — |
| fonction | `icon_pil(name, size, color)` | 360 | Icone en image PIL RGBA (taille en px reels). |
| fonction | `icon(name, size, color)` | 427 | Icone PhotoImage pour Tkinter (en cache). |
| fonction | `animate(widget, duration_ms, step, done=None, frames=None)` | 438 | Appelle step(f) avec f de 0 a 1 (adouci) pendant duration_ms, sans bloquer l'interface. |
| fonction | `themed(component)` | 465 | Le composant sera redessine (component.retheme(t)) quand la palette change. |
| fonction | `_retheme_all(t)` | 474 | — |
| fonction | `parent_bg(widget, default='bg')` | 486 | Couleur de fond du parent (pour que les coins arrondis se fondent dedans). |
| **classe** | **Button** | 496 | Bouton arrondi avec icone, survol anime et etats (primary, secondary, ghost, danger, success, ai). bg : role du fond qui l'entoure ('bg', 'surface', 'toolbar'...). |
| méthode | `Button.__init__(self, master, text='', icon_name=None, command=None, variant='secondary', size='md', bg='bg', tooltip=None, width=None, radius=None, icon_right=False, **kw)` | 503 | — |
| méthode | `Button._metrics(self)` | 528 | dimensions |
| méthode | `Button.colors(self, t)` | 534 | — |
| méthode | `Button.draw(self)` | 552 | — |
| méthode | `Button.retheme(self, t)` | 603 | — |
| méthode | `Button._set_hover(self, inside)` | 606 | — |
| méthode | `Button._press(self, _event)` | 617 | — |
| méthode | `Button._release(self, event)` | 622 | — |
| méthode | `Button.invoke(self)` | 631 | — |
| méthode | `Button.set_enabled(self, enabled)` | 635 | — |
| méthode | `Button.set_text(self, text=None, icon_name=None, variant=None)` | 640 | — |
| fonction | `ellipsize(text, measure, room)` | 650 | Raccourcit text avec « … » pour tenir dans room pixels (police measure). |
| fonction | `IconButton(master, icon_name, command=None, tooltip=None, size='md', variant='ghost', bg='bg', **kw)` | 659 | Bouton carre ne montrant qu'une icone (avec infobulle). |
| **classe** | **Toggle** | 666 | Interrupteur moderne (remplace une case a cocher). variable : tk.BooleanVar. |
| méthode | `Toggle.__init__(self, master, variable=None, command=None, bg='bg', **kw)` | 669 | — |
| méthode | `Toggle.toggle(self)` | 680 | — |
| méthode | `Toggle._follow(self)` | 685 | — |
| méthode | `Toggle.draw(self)` | 694 | — |
| méthode | `Toggle.retheme(self, t)` | 708 | — |
| **classe** | **Segmented** | 714 | Selecteur segmente : items = [(valeur, libelle, icone ou None)] ; la pastille glisse (180 ms). |
| méthode | `Segmented.__init__(self, master, items, variable, command=None, bg='bg', segment_width=None, size='md', **kw)` | 717 | — |
| méthode | `Segmented._index(self)` | 730 | — |
| méthode | `Segmented._seg(self)` | 734 | — |
| méthode | `Segmented.draw(self)` | 739 | — |
| méthode | `Segmented._click(self, event)` | 769 | — |
| méthode | `Segmented._motion(self, event)` | 776 | — |
| méthode | `Segmented._set_hover(self, index)` | 780 | — |
| méthode | `Segmented._slide(self)` | 785 | — |
| méthode | `Segmented.retheme(self, t)` | 793 | — |
| **classe** | **Card** | 799 | Carte arrondie (fond 'surface', bordure fine, ombre douce). Mettre les enfants dans card.body. La hauteur suit le contenu ; la largeur suit le pack/grid de la carte. |
| méthode | `Card.__init__(self, master, padding=16, radius=14, bg='bg', fill='surface', shadow=True, border=True, stretch=False, **kw)` | 803 | — |
| méthode | `Card._fit(self, _event=None)` | 817 | — |
| méthode | `Card._resize(self, event)` | 824 | — |
| méthode | `Card._draw_back(self)` | 836 | — |
| méthode | `Card.retheme(self, t)` | 857 | — |
| **classe** | **Scrollbar** | 865 | Barre de defilement fine et arrondie, qui s'elargit au survol. A brancher comme une ttk.Scrollbar : widget.configure(yscrollcommand=bar.set) ; bar.command = widget.yview. |
| méthode | `Scrollbar.__init__(self, master, command=None, orient='vertical', bg='bg', autohide=True, **kw)` | 869 | — |
| méthode | `Scrollbar.set(self, first, last)` | 885 | — |
| méthode | `Scrollbar._grow(self, target)` | 889 | — |
| méthode | `Scrollbar.draw(self)` | 897 | — |
| méthode | `Scrollbar._press(self, event)` | 918 | — |
| méthode | `Scrollbar._move(self, event)` | 926 | — |
| méthode | `Scrollbar.retheme(self, t)` | 933 | — |
| fonction | `bind_wheel(area, target)` | 937 | Molette de la souris : fait defiler target tant que le pointeur est au-dessus de area. |
| **classe** | **ScrollArea** | 952 | Zone qui defile verticalement (contenu dans .inner) avec la barre fine de GUELAGLOU. |
| méthode | `ScrollArea.__init__(self, master, bg='bg', **kw)` | 955 | — |
| méthode | `ScrollArea.retheme(self, t)` | 971 | — |
| **classe** | **Tooltip** | 979 | Infobulle moderne (apparait apres 450 ms). |
| méthode | `Tooltip.__init__(self, widget, text)` | 982 | — |
| méthode | `Tooltip._schedule(self, _event=None)` | 988 | — |
| méthode | `Tooltip._cancel(self)` | 992 | — |
| méthode | `Tooltip._show(self)` | 1000 | — |
| méthode | `Tooltip._hide(self, _event=None)` | 1028 | — |
| **classe** | **Badge** | 1040 | Petite pastille de texte (horodatage, « Recommandé »...). kind : 'accent', 'muted', 'success'... |
| méthode | `Badge.__init__(self, master, text, kind='accent', bg='surface', **kw)` | 1043 | — |
| méthode | `Badge.draw(self)` | 1049 | — |
| méthode | `Badge.set(self, text=None, kind=None)` | 1065 | — |
| méthode | `Badge.retheme(self, t)` | 1070 | — |
| fonction | `style_titlebar(window, t=None)` | 1076 | Windows 11 : barre de titre sombre ou claire, couleur du fond de GUELAGLOU (sinon : ne fait rien). |
| fonction | `follow_titlebar(window)` | 1099 | Garde la barre de titre de window assortie a la palette (et a ses changements). |
| fonction | `toast(root, text, kind='success', duration=3200)` | 1118 | Notification discrete en bas a droite de la fenetre (glisse et s'efface toute seule). |
| **classe** | **Dim** | 1193 | Voile sombre (et flou si possible) pose sur une fenetre pendant une fenetre modale. |
| méthode | `Dim.__init__(self, root, blur=True, strength=0.45)` | 1196 | — |
| méthode | `Dim.close(self)` | 1227 | — |
| **classe** | **Modal** | 1236 | Fenetre modale sans cadre Windows : carte arrondie centree sur la fenetre parente, fond voile. Mettre le contenu dans self.body. close(valeur) la ferme ; self.result garde la valeur. |
| méthode | `Modal.__init__(self, root, width=460, dim=True, blur=True, radius=22, closable=True)` | 1240 | — |
| méthode | `Modal._start_drag(self, event)` | 1271 | — |
| méthode | `Modal._do_drag(self, event)` | 1274 | — |
| méthode | `Modal._layout(self)` | 1278 | — |
| méthode | `Modal.show(self, animate_in=True)` | 1288 | Centre la carte, l'anime (apparition + leger glissement) et attend sa fermeture. |
| méthode | `Modal.close(self, value=None)` | 1322 | — |
| fonction | `message(root, kind, title, text, details=None, buttons=None, default=None)` | 1333 | Fenetre de message moderne. kind : success, error, warning, info, question. buttons = [(libelle, variante)] ; renvoie le libelle clique (ou None si fermee par Echap). details : texte technique, cache derriere « Afficher les détails techniques ». |
| fonction | `ask_long_text(root, title, text, value='', ok='Valider', height=12)` | 1390 | Fenetre de saisie sur plusieurs lignes (paroles d'un chant...). Renvoie le texte (peut etre vide) ou None. |
| fonction | `ask_text(root, title, text, value='', ok='Valider')` | 1410 | Petite fenetre de saisie (nom d'une palette...). Renvoie le texte ou None. |
| **classe** | **Slider** | 1432 | Curseur moderne : piste arrondie, partie remplie a la couleur d'accent, bouton rond qui grossit au survol. |
| méthode | `Slider.__init__(self, master, from_=0.0, to=1.0, variable=None, command=None, length=120, bg='bg', step=None, **kw)` | 1435 | — |
| méthode | `Slider.get(self)` | 1452 | — |
| méthode | `Slider.set(self, value, notify=True)` | 1455 | — |
| méthode | `Slider._grow(self, target)` | 1463 | — |
| méthode | `Slider._drag(self, event)` | 1471 | — |
| méthode | `Slider._wheel(self, event)` | 1478 | — |
| méthode | `Slider.draw(self)` | 1483 | — |
| méthode | `Slider.retheme(self, t)` | 1502 | — |
| **classe** | **Dropdown** | 1508 | Menu flottant arrondi (options avec coche). options = [(valeur, libelle)] ou [(valeur, libelle, icone)] ou [(valeur, libelle, icone ou None, indication)]. L'indication (18/12/2026) s'affiche en petit et en gris a droite (ex. ce qui marche pour une langue : « texte · écoute Whisper · voix Piper ») ; la recherche la lit… |
| méthode | `Dropdown.__init__(self, anchor, options, selected=None, command=None, width=None, title=None, max_rows=12)` | 1516 | — |
| méthode | `Dropdown._focus_check(self)` | 1679 | — |
| méthode | `Dropdown.close(self)` | 1687 | — |
| **classe** | **Select** | 1696 | — |
| méthode | `Select.__init__(self, master, values, value=None, command=None, bg='bg', width=None, label=None, icon_name=None, size='md', title=None, **kw)` | 1701 | — |
| méthode | `Select._text(self)` | 1710 | — |
| méthode | `Select.draw(self)` | 1714 | — |
| méthode | `Select._metrics(self)` | 1725 | — |
| méthode | `Select._open_menu(self)` | 1729 | — |
| méthode | `Select._chosen(self, value)` | 1732 | — |
| méthode | `Select.get(self)` | 1737 | — |
| méthode | `Select.set(self, value)` | 1740 | — |
| méthode | `Select.current(self, index=None)` | 1745 | — |
| méthode | `Select.set_values(self, values, value=None)` | 1752 | — |

### `video-locale/glou_video_ui.py`

```text
GUIDE -- composants propres a GUELAGLOU Video (lecteur, frise de lecture, transcription en cartes).
 - Timeline : frise interactive (partie lue, parties deja traduites, reperes des phrases, curseur rond,
   heure au survol, clic / glisser pour se deplacer).
 - TranscriptList : transcription en cartes cliquables, liste virtualisee (seules les cartes visibles
   sont dessinees : fluide meme avec des milliers de phrases), recherche, copie, modification.
 - VideoScreen : ecran de la video (zoom, deplacement de l'image, zones de securite, cadre du format
   de sortie) ; l'image vient du decodeur de polyglot_video.py.
```

*Composants du lecteur GUELAGLOU Video.*

Réglages : `SPEAKER_COLORS` (l. 176) — 4F7BFF", "#E0567A", "#2BA672", "#E59A2B", "#8E5CF0", "#1FA3B8", "#C2563B", "#6B7A90"]

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `clock(seconds)` | 19 | — |
| fonction | `fold(text)` | 24 | Texte sans accents ni majuscules (pour la recherche). |
| **classe** | **Timeline** | 31 | Frise de lecture. on_seek(secondes) au relachement ; on_drag(True/False) pendant le glisser. |
| méthode | `Timeline.__init__(self, master, on_seek, on_drag=None, bg='toolbar')` | 34 | — |
| méthode | `Timeline.set_duration(self, duration)` | 51 | — |
| méthode | `Timeline.set_position(self, position)` | 55 | — |
| méthode | `Timeline.set_covered(self, covered)` | 63 | — |
| méthode | `Timeline.set_segments(self, segments)` | 67 | segments = [(debut, fin)] des phrases (reperes sur la frise). |
| méthode | `Timeline._px(self, seconds)` | 72 | — |
| méthode | `Timeline._seconds(self, x)` | 76 | — |
| méthode | `Timeline._grow(self, target)` | 80 | — |
| méthode | `Timeline._leave(self, _event)` | 88 | — |
| méthode | `Timeline._motion(self, event)` | 92 | — |
| méthode | `Timeline._press(self, event)` | 96 | — |
| méthode | `Timeline._move(self, event)` | 103 | — |
| méthode | `Timeline._release(self, event)` | 108 | — |
| méthode | `Timeline.redraw(self, static=False)` | 114 | — |
| méthode | `Timeline.retheme(self, t)` | 169 | — |
| **classe** | **TranscriptList** | 179 | Transcription en cartes. app fournit : items (liste de dicts start/end/original/translation), show_source (BooleanVar), transcript_click(index), edit_item(index), copy_text(texte). |
| méthode | `TranscriptList.__init__(self, master, app, bg='surface')` | 183 | — |
| méthode | `TranscriptList._fonts(self)` | 208 | ---- mesures |
| méthode | `TranscriptList._lines(self, text, measure, width)` | 211 | Nombre de lignes une fois le texte coupe a la largeur width. |
| méthode | `TranscriptList._card_height(self, item, width, fonts)` | 229 | — |
| méthode | `TranscriptList.relayout(self, keep=True)` | 238 | — |
| méthode | `TranscriptList.append(self, index)` | 257 | Ajout d'une phrase a la fin (sans tout recalculer). |
| méthode | `TranscriptList.index_at(self, y)` | 268 | — |
| méthode | `TranscriptList.draw(self)` | 273 | ---- dessin (seulement les cartes visibles) |
| méthode | `TranscriptList._draw_actions(self, t, index, width, y, fill)` | 351 | — |
| méthode | `TranscriptList._draw_empty(self, t)` | 363 | — |
| méthode | `TranscriptList._scroll_command(self, *args)` | 375 | ---- interactions |
| méthode | `TranscriptList._wheel(self, event)` | 380 | — |
| méthode | `TranscriptList._user_scrolled(self)` | 386 | — |
| méthode | `TranscriptList._set_hover(self, index)` | 390 | — |
| méthode | `TranscriptList._hit(self, event)` | 395 | — |
| méthode | `TranscriptList._motion(self, event)` | 404 | — |
| méthode | `TranscriptList._click(self, event)` | 409 | — |
| méthode | `TranscriptList._double(self, event)` | 428 | — |
| méthode | `TranscriptList.set_active(self, index, follow=True)` | 434 | ---- suivi de la lecture |
| méthode | `TranscriptList.scroll_to(self, index)` | 442 | Garde la carte vers le tiers haut de la liste. |
| méthode | `TranscriptList.search(self, query)` | 453 | ---- recherche |
| méthode | `TranscriptList.next_match(self, step=1)` | 466 | — |
| méthode | `TranscriptList.retheme(self, t)` | 472 | — |
| **classe** | **VideoScreen** | 490 | Ecran noir de la video : image centree, zoom (molette + Ctrl), deplacement (glisser), cadre d'un format de sortie et zones de securite. |
| méthode | `VideoScreen.__init__(self, master, on_click=None, on_double=None)` | 494 | — |
| méthode | `VideoScreen.set_image(self, photo)` | 513 | — |
| méthode | `VideoScreen.show_placeholder(self, text=None, icon_name='upload')` | 519 | — |
| méthode | `VideoScreen.image_box(self)` | 527 | (x, y, largeur, hauteur) de l'image affichee dans l'ecran. |
| méthode | `VideoScreen.layout(self)` | 536 | — |
| méthode | `VideoScreen.set_zoom(self, zoom)` | 580 | ---- zoom et deplacement |
| méthode | `VideoScreen._wheel(self, event)` | 587 | — |
| méthode | `VideoScreen._down(self, event)` | 591 | — |
| méthode | `VideoScreen._drag(self, event)` | 594 | — |
| méthode | `VideoScreen._up(self, event)` | 604 | — |
| méthode | `VideoScreen.retheme(self, t)` | 613 | — |

### `video-locale/installer_video.py`

*Installe GUELAGLOU Video (anciennement Polyglot Video) : compile le .exe avec son icone et cree les raccourcis Bureau et menu Demarrer, installe Pillow si besoin (Internet une fois). Aucun droit administrateur.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `write(message)` | 16 | — |
| fonction | `find_csc()` | 21 | — |
| fonction | `ps_quote(value)` | 30 | — |
| fonction | `ensure_pillow()` | 34 | Phase 5 : Pillow (licence MIT-CMU) dessine les sous-titres incrustes. Installe s'il manque. |
| fonction | `main()` | 46 | — |

### `video-locale/lien_video.py`

```text
GUIDE -- lire une video a partir d'un lien (YouTube, Facebook, TikTok, X, Vimeo... plus de 1000 sites).
 - yt-dlp (licence Unlicense, domaine public ; accord de l'utilisateur le 16/12/2026) recupere la video.
 - Tout passe par un PROCESSUS SEPARE (python -m yt_dlp) : le lecteur garde son garde-fou « 100 % hors ligne »,
   Internet n'est utilise que quand l'utilisateur colle un lien et clique sur « Lire ».
 - infos(url)            : titre, duree, site, qualites disponibles (sans rien telecharger).
 - recuperer(...)        : image et son recuperes separement dans la qualite choisie, puis assembles par PyAV
                           (sans FFmpeg) ; progression reelle (pourcentage, vitesse, temps restant), annulable.
 - LinkDialog           : fenetre « Lire une vidéo à partir d'un lien » de GUELAGLOU Vidéo.
Les videos sont rangees dans Videos\GUELAGLOU - liens (le meme lien deja recupere n'est pas retelecharge).
A utiliser pour ses propres videos ou des videos que l'on a le droit d'utiliser (conditions des sites).
```

*Lecture de videos a partir d'un lien (yt-dlp dans un processus separe).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `python()` | 32 | — |
| fonction | `js_args()` | 38 | YouTube demande de resoudre un petit calcul JavaScript avant de donner certaines pistes (sinon : erreur 403). yt-dlp utilise Node.js s'il est deja installe sur le PC (sinon, il fait sans : certaines pistes peuvent manquer). |
| fonction | `installed()` | 46 | — |
| fonction | `looks_like_url(text)` | 54 | — |
| fonction | `_run(args, timeout=60)` | 59 | — |
| fonction | `friendly(error)` | 67 | Message d'erreur yt-dlp -> phrase claire. |
| fonction | `infos(url)` | 85 | Titre, duree, site et qualites (hauteurs d'image) disponibles. |
| fonction | `estimate_size(raw, height)` | 98 | Taille approximative (octets) de l'image (hauteur <= height) + du son, d'apres les infos du site. |
| fonction | `safe_name(text)` | 115 | — |
| fonction | `target_path(info, height)` | 120 | — |
| fonction | `_download(url, fmt, out_template, progress, cancel, part, parts)` | 129 | Un passage yt-dlp ; progress(fraction totale, vitesse, reste). Renvoie le chemin du fichier obtenu. |
| fonction | `recuperer(info, height, progress, cancel)` | 161 | Recupere la video dans la qualite choisie et renvoie le chemin du fichier pret a lire. |
| fonction | `merge(video, audio, final)` | 204 | Assemble l'image et le son sans les reencoder (PyAV). MP4 si possible, sinon MKV. |
| fonction | `install(progress=None)` | 237 | Installe yt-dlp dans le Python de GUELAGLOU (Internet necessaire une fois). |
| fonction | `human_time(seconds)` | 245 | — |
| **classe** | **LinkDialog** | 252 | « Lire une vidéo à partir d'un lien » : coller le lien, choisir la qualite, recuperer puis ouvrir. |
| méthode | `LinkDialog.__init__(self, app, url='')` | 255 | — |
| méthode | `LinkDialog.show(self)` | 305 | — |
| méthode | `LinkDialog.later(self, action)` | 308 | — |
| méthode | `LinkDialog._poll(self)` | 311 | — |
| méthode | `LinkDialog.paste(self)` | 322 | — |
| méthode | `LinkDialog.say(self, text, kind='muted')` | 329 | — |
| méthode | `LinkDialog.busy(self, on, label=None)` | 332 | — |
| méthode | `LinkDialog.search(self)` | 337 | — |
| méthode | `LinkDialog._install_then(self, url)` | 353 | — |
| méthode | `LinkDialog._infos(self, url)` | 362 | — |
| méthode | `LinkDialog.show_info(self, info)` | 370 | — |
| méthode | `LinkDialog.mode_changed(self)` | 428 | — |
| méthode | `LinkDialog.fetch(self)` | 444 | — |
| méthode | `LinkDialog._fetch(self, height)` | 472 | — |
| méthode | `LinkDialog._progress(self, fraction, speed, eta)` | 493 | — |
| méthode | `LinkDialog.draw_bar(self, fraction)` | 502 | — |
| méthode | `LinkDialog.done(self, path, online=False)` | 515 | — |
| méthode | `LinkDialog.close(self)` | 520 | — |
| fonction | `open_dialog(app, url='')` | 525 | — |

### `video-locale/mes_travaux.py`

```text
GUIDE -- « Mes travaux » : les videos deja ouvertes dans GUELAGLOU Video (fichiers du PC et liens en ligne).
 - La liste est gardee sur ce PC dans glou_travaux.json (dossier du logiciel) : elle reste apres la fermeture.
   Rien n'est copie : chaque travail pointe vers la video et vers sa traduction deja enregistree
   (<video>.polyglot.json, ou <...>.lien.polyglot.json dans %LOCALAPPDATA%\GUELAGLOU\liens pour un lien).
 - record(...) est appele par polyglot_video.py a l'ouverture, a chaque sauvegarde de la traduction et a la fermeture
   (position de lecture, nombre de lignes, part traduite). add_exports(...) note les fichiers exportes.
 - WorksWindow : fenetre « Mes travaux » (recherche, Reprendre, dossier, page du lien, retirer de la liste).
   « Retirer de la liste » n'efface AUCUN fichier.
 - find_old_works() : retrouve les travaux faits avant cette liste (traductions .polyglot.json deja sur le PC).
```

*Liste des travaux de GUELAGLOU Video (videos deja traduites) et fenetre pour les reprendre.*

Réglages : `LIMIT` (l. 26) — au-dela, les plus anciens sortent de la liste (fichiers gardes)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_read()` | 30 | — |
| fonction | `_write(data)` | 38 | — |
| fonction | `exists()` | 47 | — |
| fonction | `entries()` | 51 | Travaux du plus recent au plus ancien. |
| fonction | `settings()` | 58 | — |
| fonction | `set_setting(key, value)` | 63 | — |
| fonction | `record(video, **fields)` | 70 | Cree ou met a jour le travail d'une video (champs donnes seulement). |
| fonction | `add_exports(video, paths)` | 85 | Fichiers exportes (video MP4, .srt...) : gardes avec le travail pour les retrouver plus tard. |
| fonction | `forget(video)` | 101 | Retire un travail de la liste (aucun fichier n'est efface). |
| fonction | `is_link(path)` | 109 | — |
| fonction | `available(work)` | 113 | — |
| fonction | `_from_cache(cache)` | 117 | Travail retrouve a partir d'une traduction deja enregistree (<video>.polyglot.json). |
| fonction | `find_old_works(extra_folders=(), stop=None)` | 149 | Cherche les traductions deja faites (liens en ligne, Videos, Telechargements, Bureau, Documents...). Ajoute a la liste celles qui n'y sont pas encore. Renvoie le nombre de travaux ajoutes. |
| fonction | `clock(seconds)` | 190 | — |
| fonction | `when(stamp)` | 196 | — |
| **classe** | **WorksWindow** | 212 | Fenetre « Mes travaux » : chaque video deja traduite, a reprendre la ou on s'etait arrete. |
| méthode | `WorksWindow.__init__(self, app, language_name, resume)` | 215 | — |
| méthode | `WorksWindow.show(self)` | 222 | — |
| méthode | `WorksWindow.visible(self)` | 282 | ---- liste |
| méthode | `WorksWindow.languages(self, work)` | 292 | — |
| méthode | `WorksWindow.fill(self)` | 298 | — |
| méthode | `WorksWindow.row(self, parent, work)` | 323 | — |
| méthode | `WorksWindow.open(self, work)` | 403 | ---- actions |
| méthode | `WorksWindow.resume_first(self)` | 407 | — |
| méthode | `WorksWindow.remove(self, work)` | 412 | — |
| méthode | `WorksWindow.forget_missing(self)` | 417 | — |
| méthode | `WorksWindow.show_folder(self, work)` | 425 | — |
| méthode | `WorksWindow.select(path)` | 429 | — |
| méthode | `WorksWindow.open_page(self, work)` | 435 | — |
| méthode | `WorksWindow.find_old(self)` | 442 | — |

### `video-locale/moteur_export.py`

```text
GUIDE -- moteur d'exportation de GUELAGLOU Video (sans interface ; utilise par centre_export.py).
 - CONTENTS      : ce que l'on peut exporter (video traduite + sous-titres, doublage, audio seul, fichiers...).
 - FORMATS       : conteneurs video (MP4, MOV, MKV, AVI, WebM, GIF), audio, sous-titres, transcription.
 - QUALITIES     : niveaux de qualite (Economique ... Sans perte) -> reglages de chaque encodeur.
 - Capabilities  : detecte ce que l'ordinateur sait vraiment encoder (NVIDIA, AMD, Intel, processeur),
                   avec les limites de taille (ex. H.264 NVIDIA limite a 4096 px) ; garde le resultat 30 jours.
 - run_job()     : execute UNE sortie (avec progression reelle, pause, annulation, verification du fichier).
 - estimate()    : taille et duree estimees d'une sortie.
Le fichier d'origine n'est jamais modifie ; on ecrit dans un fichier temporaire, renomme a la fin.
Licences : PyAV (BSD-3) / FFmpeg (LGPL) ; SVT-AV1 (BSD-2 + brevets AOM) ; libvpx (BSD-3) ; LAME (LGPL) ;
           Opus (BSD-3) ; FLAC (BSD-3) ; libx264 / libx265 (GPL, autorises par l'utilisateur le 15/12/2026).
```

*Moteur d'exportation de GUELAGLOU Video : video, audio, sous-titres et transcription.*

Réglages : `COMPLEX_SCRIPTS` (l. 548) — ecritures qui demandent une mise en forme (HarfBuzz)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **Cancelled** | 126 | — |
| fonction | `_try_encoder(name, w, h, options=None, pix=None)` | 132 | Essaie vraiment l'encodeur (3 images en memoire). Renvoie None si OK, sinon le message d'erreur. |
| **classe** | **Capabilities** | 152 | Ce que cet ordinateur sait encoder : {(codec, moteur): {"ok": bool, "max": [w, h] ou None, "erreur": str}}. |
| méthode | `Capabilities.__init__(self)` | 157 | — |
| méthode | `Capabilities.load(self)` | 162 | — |
| méthode | `Capabilities.detect(self, progress=None)` | 173 | Teste chaque codec / moteur (quelques secondes) ; plus grande taille acceptee jusqu'a la 8K. |
| méthode | `Capabilities.engines_for(self, codec)` | 199 | — |
| méthode | `Capabilities.check(self, codec, engine, w, h)` | 202 | (possible, explication). engine 'auto' = le premier qui convient (GPU d'abord). |
| méthode | `Capabilities.best(self, codec, engine, w, h)` | 223 | Liste ordonnee des encodeurs a essayer : (nom, moteur). |
| fonction | `encoder_options(name, quality, w, h, fps, bitrate=None, crf=None)` | 244 | Reglages de l'encodeur pour un niveau de qualite. Renvoie (options, debit en bit/s ou None). |
| fonction | `estimate(duration, w, h, fps, quality, bitrate=None, audio_bitrate=192000, codec='h264', kind='video', engine='auto')` | 284 | Taille (octets) et temps d'encodage (secondes) estimes. |
| fonction | `_source_items(items, lang)` | 312 | Phrases a utiliser : traduction, original ou bilingue. |
| fonction | `_clip_items(items, start, end)` | 323 | Phrases d'un extrait, decalees pour commencer a 0. |
| fonction | `_wait(pause, cancel)` | 341 | — |
| fonction | `translate_items(items, language, target, progress=None, cancel=None)` | 350 | Traduit les phrases (texte d'origine) vers une autre langue avec le moteur local (ou l'IA en ligne active). |
| fonction | `write_subtitles(path, items, fmt, style=None, size=(1920, 1080), target=None, language=None, bilingual=False)` | 374 | — |
| fonction | `_ssa_color(value)` | 414 | — |
| fonction | `_rows(items, lang)` | 419 | — |
| fonction | `write_transcript(path, items, fmt, lang='translation', title='Transcription', language=None, target=None)` | 427 | — |
| fonction | `_write_xlsx(path, rows, lang, title)` | 487 | Classeur Excel minimal (format Office Open XML, ecrit avec zipfile : aucune bibliotheque en plus). |
| fonction | `_write_pdf(path, rows, lang, title, target)` | 555 | PDF a texte selectionnable (fpdf2, LGPL-3.0). Chinois, japonais, coreen, arabe, persan, hindi, amharique : mise en forme par HarfBuzz (uharfbuzz, Apache-2.0 / MIT) et police Windows adaptee. Si quelque chose manque (police, composant), pages image dessinees avec Pillow en secours. |
| fonction | `_add_font_file(pdf, family, filename)` | 566 | Ajoute une police (.ttf ou .ttc) aux styles normal et gras ; False si impossible. |
| fonction | `_write_pdf_text(path, rows, lang, title, target)` | 582 | — |
| fonction | `_write_pdf_image(path, rows, lang, title, target)` | 616 | PDF A4 dessine avec Pillow (toutes les ecritures : latin, arabe, chinois, devanagari...). Le texte est une image : il s'imprime et se lit partout, mais ne se selectionne pas. |
| fonction | `_audio_frames(source_path, track, start, end)` | 679 | Generateur : morceaux (canaux, n) float32 a 48 kHz stereo du son d'origine, de start a end. |
| fonction | `write_audio(path, fmt, source_path, track=0, start=None, end=None, mode='original', dub=None, duration=None, bitrate=192000, rate=48000, channels=2, progress=None, cancel=None, pause=None)` | 706 | Fichier audio : son d'origine, voix traduite seule, ou melange. |
| fonction | `open_video_encoder(out, job, w, h, fps, notes, progress)` | 772 | Ajoute le flux video avec le meilleur encodeur qui marche ; repli automatique (et signale). |
| fonction | `run_job(job, progress=None, cancel=None, pause=None)` | 800 | Execute une sortie. job : dict (voir centre_export.make_job). progress(etape, fraction, infos). Renvoie un dict de resultat (chemin, taille, duree, resolution, encodeur, temps, remarques). |
| fonction | `_mention_timbre(out, dub)` | 886 | Phase 4 (26/12/2026) : un fichier dont le doublage garde la voix d'origine (OpenVoice) le dit dans ses informations (champ « commentaire », visible dans Proprietes > Details sous Windows). |
| fonction | `_build_dub(job, items, target, progress, cancel)` | 897 | — |
| fonction | `verify(path, kind, fmt)` | 925 | Verifie que le fichier est lisible et complet ; renvoie duree / resolution reelles. |
| fonction | `_render_video(job, items, target, temporary, progress, cancel, pause, notes)` | 959 | — |
| fonction | `_mux_soft_subs(out, stream, items, fmt)` | 1183 | Ecrit les sous-titres comme une piste que le lecteur peut activer ou desactiver. |
| fonction | `_render_gif(job, source, vin, rotation, framer, renderer, cues, a, b, fps, W, H, temporary, progress, cancel, pause, notes)` | 1201 | GIF anime : images reduites, palette adaptee a chaque image (Pillow). |

### `video-locale/polyglot_video.py`

*GUELAGLOU Video (anciennement Polyglot Video) : lecteur video local avec traduction en direct et sous-titres.*

Réglages : `APP_DIR` (l. 26) — ...\Polyglot_Sans_Code_V14\video-locale ; `ROOT` (l. 27) — ...\Polyglot_Sans_Code_V14 ; `MMS_SOURCES` (l. 58) — langues lues par Meta MMS ; `_AFRICAN_36` (l. 67) — langues traduites par NLLB-200 ; `SOURCES` (l. 93) — sans ecoute : utilisable avec les sous-titres d'un site ; `AFRICAN` (l. 94) — langues traduites par NLLB-200 ; `AUDIO_CODES` (l. 95) — ecoutees par Whisper quand on les choisit ; `CLOSE_TIMEOUT` (l. 115) — secondes : au-dela, la fermeture est forcee (App.close) ; `REFRESH_STATE` (l. 116) — position a reprendre apres « Actualiser » ; `VIDEO_PREFS` (l. 117) — langues, volume, disposition... (cree au premier reglage) ; `DEFAULT_SPLIT` (l. 118) — lecteur 60 % / transcription 40 %

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_sans_accents(texte)` | 84 | — |
| fonction | `language_choices(table)` | 100 | Options d'une liste deroulante de langues : (nom, nom, icone, indication de ce qui marche). |
| fonction | `load_video_prefs()` | 125 | — |
| fonction | `save_video_prefs(prefs)` | 133 | — |
| fonction | `friendly_error(text)` | 142 | Message comprehensible a partir d'une erreur technique. |
| fonction | `log(message)` | 155 | Ecrit une ligne horodatee dans polyglot-video.log (a lire en cas de probleme). |
| fonction | `clock(seconds)` | 160 | Formate des secondes en m:ss ou h:mm:ss pour l'affichage du temps. |
| fonction | `srt_time(seconds)` | 166 | Formate des secondes au format SRT (00:01:02,345). |
| fonction | `is_link(path)` | 176 | Vrai pour une video « lue en ligne » (fichier .lien, voir source_lien.py). |
| fonction | `open_media(path, kind='video', track=0)` | 181 | Ouvre une video locale ou le flux Internet d'un .lien (meme objet PyAV dans les deux cas). |
| fonction | `probe(path)` | 190 | Duree, taille de l'image (ou None) et presence du son. |
| fonction | `audio_tracks(path)` | 212 | Noms des pistes audio du fichier : ['Piste 1 · français · stéréo', ...]. |
| fonction | `read_audio(container, stream, start, end, rate, layout, fmt)` | 232 | Decode le son entre start et end (secondes), reechantillonne, renvoie un tableau numpy entrelace. |
| fonction | `_read_audio(container, stream, start, end, rate, layout, fmt, channels)` | 269 | — |
| fonction | `dangling(text)` | 308 | Vrai si la phrase se termine par un mot qui appelle une suite (de, the, and...) : on ne coupe pas la ligne la. |
| fonction | `new_line_word(word)` | 313 | Un mot avec majuscule (hors « I ») commence souvent une nouvelle ligne de chant sans ponctuation. |
| fonction | `song_suspicious(segment)` | 332 | Filtre anti-texte-invente adapte au chant (refrains repetes, voix couverte par la musique). |
| fonction | `join_fragments(lines, gap=2.5, longest=12.0)` | 340 | Chant : un bout de vers isole (« Is the Lord », « lifted. ») se traduit mal tout seul ; il est rattache au vers voisin. |
| fonction | `translation_cloud_ready()` | 371 | — |
| **classe** | **Lyrics** | 379 | Paroles deja entendues dans le chant. Un vers revient souvent (refrain) : quand un mot y differe une seule fois alors que les autres fois disent autre chose (« love » 1 fois / « Lord » 3 fois dans « I saw the _ »), la version la plus entendue l'emporte. |
| méthode | `Lyrics.__init__(self)` | 384 | — |
| méthode | `Lyrics.words(text)` | 388 | — |
| méthode | `Lyrics.counts(self, before, after)` | 391 | Mots entendus entre ces voisins (2 mots avant, 2 mots apres), dans toutes les lignes. |
| méthode | `Lyrics.better(self, text)` | 401 | (mot faux, bon mot, mot d'avant) pour cette ligne d'apres les autres lignes, sinon None. Le contexte est large (2 mots de chaque cote) pour ne corriger que des vers vraiment repetes. |
| méthode | `Lyrics.cased(self, word)` | 414 | Le mot comme il est ecrit le plus souvent dans les paroles (« Lord » et non « lord »). |
| méthode | `Lyrics.replace(self, text, wrong, right, before)` | 422 | — |
| méthode | `Lyrics.correct(self, text)` | 431 | — |
| méthode | `Lyrics.add(self, start, text)` | 435 | Ajoute une ligne ; renvoie les corrections a faire dans les lignes deja affichees. |
| fonction | `song_piece(engine, text, language, target)` | 449 | Traduit un morceau de vers ; un mot simplement repete (« Holy, holy, holy ») est traduit une fois. |
| fonction | `_lyric_keys(text)` | 481 | — |
| fonction | `lyric_clauses(text)` | 488 | Lignes de reference decoupees en propositions (virgule, point) : chaque morceau peut remplacer une ligne. |
| fonction | `best_lyric(sentence, clauses)` | 512 | Proposition de reference qui dit la meme chose que cette phrase traduite, sinon None. |
| fonction | `apply_lyrics(translation, clauses)` | 539 | Remplace chaque phrase de la traduction par la ligne de reference correspondante quand il y en a une. |
| fonction | `_fix_lyric_case(text, sentence='')` | 568 | — |
| fonction | `lyrics_path(video)` | 580 | — |
| fonction | `media_title(video)` | 584 | Titre de la video (page du site pour un lien, sinon nom du fichier). |
| fonction | `split_segment(segment, longest=7.0)` | 595 | Decoupe un long passage (souvent du chant) en lignes courtes, grace au temps de chaque mot. |
| fonction | `merge_lines(lines, longest=10.0, most_words=32)` | 619 | Relie les morceaux d'une meme phrase (fin sans ponctuation, petite pause) en une seule ligne. Un tres court debut de phrase (« I see », « Et puis ») est relie a la suite meme apres une pause chantee. |
| fonction | `mci(command)` | 643 | Envoie une commande au lecteur audio Windows (winmm / MCI). Sert d'horloge a toute l'application. |
| **classe** | **AudioPlayer** | 653 | Joue le son par tranches WAV de 60 s avec le lecteur integre de Windows (MCI). |
| méthode | `AudioPlayer.__init__(self, path, duration, has_audio, tmpdir, track=0, speed=1.0)` | 661 | — |
| méthode | `AudioPlayer._worker(self)` | 676 | — |
| méthode | `AudioPlayer.prepare(self, index)` | 708 | Prepare a l'avance le fichier WAV du morceau 'index' (60 s). |
| méthode | `AudioPlayer._close(self)` | 717 | — |
| méthode | `AudioPlayer._start(self, index, offset)` | 725 | — |
| méthode | `AudioPlayer.play(self, at=None)` | 760 | — |
| méthode | `AudioPlayer.pause(self)` | 772 | — |
| méthode | `AudioPlayer.seek(self, at)` | 778 | Deplace la lecture du son a 'at' secondes. |
| méthode | `AudioPlayer.set_speed(self, speed)` | 785 | Change la vitesse de lecture (le son repart a la meme position). |
| méthode | `AudioPlayer.set_volume(self, value)` | 792 | — |
| méthode | `AudioPlayer.position(self)` | 800 | — |
| méthode | `AudioPlayer.buffering(self)` | 814 | — |
| méthode | `AudioPlayer.tick(self)` | 817 | A appeler souvent depuis l'interface. Renvoie 'ended' a la fin du fichier. |
| méthode | `AudioPlayer.close(self)` | 849 | Arrete le son et libere les fichiers temporaires. |
| **classe** | **VideoDecoder** | 854 | Decode les images en avance et les met a la taille de l'ecran. |
| méthode | `VideoDecoder.__init__(self, path)` | 857 | — |
| méthode | `VideoDecoder.seek(self, at)` | 867 | Demande au decodeur de repartir de 'at' secondes. |
| méthode | `VideoDecoder.run(self)` | 873 | Boucle du decodeur : lit les images et les convertit au format affichable (PPM). |
| **classe** | **VoicePlayer** | 947 | Lit les traductions a voix haute, sur ce PC : voix naturelle Piper si elle est installee, sinon voix de Windows. La vitesse s'adapte pour rester calee sur la video. Phase 1 (18/12/2026) : voix d'homme ou de femme selon le reglage commun (moteur-local/voix_genre.py). |
| méthode | `VoicePlayer.__init__(self, tmpdir)` | 953 | — |
| méthode | `VoicePlayer._list_windows_voices(self)` | 970 | — |
| méthode | `VoicePlayer.windows_voice(self, language, genre=None)` | 986 | Voix Windows du genre choisi pour la langue (sinon l'autre genre), ou None. genre (Phase 3) : genre de la personne qui parle ; None = reglage commun. |
| méthode | `VoicePlayer.piper_choice(self, language, genre=None)` | 995 | Voix Piper a utiliser pour une langue, dans le genre choisi : (modele, locuteur, genre) ou None. |
| méthode | `VoicePlayer.piper_file(self, language)` | 999 | — |
| méthode | `VoicePlayer.has_piper(self, language)` | 1002 | Voix naturelle locale disponible : Piper, ou Meta MMS pour les langues africaines. |
| méthode | `VoicePlayer.describe(self, language)` | 1015 | Texte affiche a l'utilisateur pour dire quelle voix sera utilisee. |
| méthode | `VoicePlayer._worker(self)` | 1026 | -- Piper : fichiers WAV prepares a l'avance dans un fil separe |
| méthode | `VoicePlayer.prepare(self, key, text, language, budget, genre=None)` | 1068 | Demande la synthese d'une phrase a l'avance (sans la jouer). |
| méthode | `VoicePlayer.ready(self, key, language)` | 1073 | La phrase peut-elle etre dite tout de suite ? |
| méthode | `VoicePlayer.speak(self, key, text, language, budget, genre=None)` | 1078 | -- lecture |
| méthode | `VoicePlayer._send(self, message)` | 1106 | — |
| méthode | `VoicePlayer.tick(self)` | 1113 | A appeler depuis l'interface : lance le fichier Piper voulu des qu'il est pret. |
| méthode | `VoicePlayer._close(self)` | 1142 | — |
| méthode | `VoicePlayer.genre_changed(self)` | 1150 | Le genre de voix a change : les phrases deja preparees avec l'ancienne voix sont oubliees. |
| méthode | `VoicePlayer.stop(self)` | 1156 | — |
| méthode | `VoicePlayer.close(self)` | 1163 | Arrete la voix et le processus PowerShell (voix Windows). |
| fonction | `load_tools(model_name, beam, need_whisper=True)` | 1182 | Charge (une seule fois) le moteur Polyglot et le modele Whisper choisi dans 'Qualite'. |
| fonction | `reset_tools()` | 1221 | Apres un changement de reglage de l'IA en ligne : relire la configuration. |
| fonction | `cloud_status()` | 1234 | Texte court decrivant l'IA en ligne active (ou 'hors ligne'). |
| fonction | `cloud_speech()` | 1243 | Renvoie la reconnaissance vocale en ligne si elle est activee, sinon None. |
| **classe** | **Transcriber** | 1251 | Reconnait et traduit par fenetres de 30 s, en commencant la ou l'on regarde. |
| méthode | `Transcriber.__init__(self, path, duration, source, target, quality, events, covered=None, language=None, song=False, title='')` | 1256 | — |
| méthode | `Transcriber.read_window(self, container, stream, start, end)` | 1272 | Son de la fenetre a ecouter (16 kHz mono pour Whisper). Mode chant avec la separation installee (Phase 2) : la voix est d'abord isolee de la musique par Demucs, les paroles sortent plus nettes. Au moindre souci, retour au son d'origine pour toute la suite. |
| méthode | `Transcriber.fix_earlier_lyrics(self, engine, start, text)` | 1287 | Un vers entendu plusieurs fois corrige les fois ou il a ete mal entendu (« I saw the love » au tout debut, alors que le refrain dit ensuite trois fois « I saw the Lord ») : la ligne deja affichee est corrigee. |
| méthode | `Transcriber.song_second_chance(self, model, audio, language, length, found)` | 1302 | Chant : un passage bien audible qui donne tres peu de texte (essai du 17/12 : 30 s de refrain perdues d'un essai a l'autre) est relu avec d'autres reglages ; la lecture la plus fournie est gardee. |
| méthode | `Transcriber.without_prompt_echo(self, model, audio, language, prompt, segments)` | 1331 | Mode chant : sur un passage peu clair, Whisper recopie parfois la consigne (« Song lyrics. ») a la place du vers chante. Ces lignes sont retirees et le passage est relu sans consigne pour retrouver le vrai vers. |
| méthode | `Transcriber.check_pair(self, engine, language)` | 1358 | Verifie que la traduction est possible. Dioula, baoule, wolof : modele local, sinon IA en ligne. |
| méthode | `Transcriber.translate_together(self, texts)` | 1382 | IA en ligne : toutes les phrases de la tranche en une fois, avec les precedentes comme contexte, pour que la traduction garde les liens logiques d'une ligne a l'autre. None = traduire ligne par ligne. |
| méthode | `Transcriber.emit(self, kind, data)` | 1398 | Envoie un evenement (ligne, progression, erreur...) a l'interface graphique. |
| méthode | `Transcriber.next_start(self, at)` | 1403 | Prochain endroit non encore traduit a partir de 'at'. |
| méthode | `Transcriber.window_end(self, start)` | 1411 | Fin de la fenetre de travail (30 s, sans depasser la partie deja traduite). |
| méthode | `Transcriber.cover(self, a, b)` | 1419 | Note qu'une partie de la video est traduite (barre de progression). |
| méthode | `Transcriber.detect_language_online(self, speech, container, stream)` | 1429 | Avec la reconnaissance en ligne : la langue renvoyee par Whisper large sur deux passages. |
| méthode | `Transcriber.detect_language(self, model, container, stream)` | 1444 | Ecoute plusieurs passages repartis dans la video et choisit parmi les langues prises en charge. |
| méthode | `Transcriber.run(self)` | 1473 | Boucle principale : choisit la prochaine fenetre de 30 s, reconnait la parole (Whisper ou en ligne), coupe/recolle les lignes, traduit, puis envoie le resultat a l'interface. |
| fonction | `cache_path(video)` | 1713 | Fichier <video>.polyglot.json ou les traductions sont gardees pour rouvrir la video sans tout refaire. |
| fonction | `export_files(video, items, language, target)` | 1718 | Ecrit les fichiers .srt (traduit et original) et .txt a cote de la video. |
| **classe** | **App** | 1738 | Fenetre principale de Polyglot Video (Tkinter). build_toolbar = barre du haut, build_player = ecran, build_side = texte a droite, build_controls = barre du bas. |
| méthode | `App.__init__(self, root, initial=None)` | 1739 | — |
| méthode | `App.build_toolbar(self)` | 1856 | Barre superieure : logo, import, langues source -> cible, qualite, attente, Assistant IA, apparence, apercu et export. Dans une fenetre etroite, les commandes secondaires passent dans « ⋯ ». |
| méthode | `App.pref_value(self, key, table)` | 1949 | Nom memorise d'une liste (langue, qualite) s'il existe encore, sinon le premier. |
| méthode | `App.responsive_toolbar(self, force=False)` | 1955 | Fenetre etroite : on replie les commandes une a une (menu « ⋯ », icones seules...) jusqu'a ce que tout tienne, en mesurant la place vraiment necessaire (fonctionne a 100 %, 125 %, 150 %, 200 %). |
| méthode | `App.toolbar_level(self, level)` | 1969 | Applique un niveau de repli (0 = tout visible ... 7 = le plus compact). |
| méthode | `App.more_menu(self)` | 2008 | — |
| méthode | `App.start_scout(self, force=False)` | 2078 | Cherche en arriere-plan des sous-titres deja presents ; propose ensuite de les utiliser. |
| méthode | `App.start_dub_listener(self, target)` | 2125 | Doublage du site dans la langue cible : GUELAGLOU l'ecoute en arriere-plan et apprend ses traductions (doublage_site.py). Pas sur les petits ordinateurs (le calcul generait la lecture). |
| méthode | `App.learn_from_dub(self, cues)` | 2144 | Nouveaux morceaux du doublage du site : rapproches des phrases, paires sures apprises. |
| méthode | `App.fetch_site_align(self)` | 2167 | Sous-titres du site dans la langue parlee, pour recaler les sous-titres traduits (rouverture d'une video). |
| méthode | `App.start_site_scout(self, token, force=False)` | 2189 | Video en ligne : sous-titres et doublages proposes par le site (YouTube...). - sous-titres ecrits par l'auteur dans la langue cible -> traduction de reference + apprentissage ; - sous-titres ecrits dans la langue parlee -> vocabulaire (noms propres...) pour la reconnaissance ; - sous-titres traduits automatiquement… |
| méthode | `App.handle_reference(self, kind, data)` | 2250 | — |
| méthode | `App.use_reference(self, cues, kind)` | 2377 | Utilise les sous-titres de la video : traduction (ou transcription) + apprentissage. |
| méthode | `App.apply_reference_to(self, item=None)` | 2406 | Remplace les traductions par les sous-titres de la video (chaque sous-titre va a une seule phrase). Lecture douteuse sur la plus grande partie d'une phrase : la traduction GUELAGLOU est gardee (le texte de la video reste note dans item["sous_titre_video"]). Seules les phrases lues proprement sont apprises. item : la… |
| méthode | `App.show_learning(self)` | 2451 | — |
| méthode | `App.swap_languages(self)` | 2474 | Inverse langue source et langue cible quand les deux langues existent dans les deux listes. |
| méthode | `App.update_swap(self)` | 2488 | — |
| méthode | `App.build_player(self, body)` | 2495 | Zone de la video (carte sombre arrondie) et sous-titres sous l'image. |
| méthode | `App.build_side(self, body)` | 2539 | Panneau de droite : transcription en cartes, recherche, copie, suivi de la lecture. |
| méthode | `App.style_transcript(self, t)` | 2605 | Couleurs de la transcription : gerees par TranscriptList (cartes) selon le theme. |
| méthode | `App.theme_changed(self, t)` | 2609 | Palette ou mode change (fenetre Apparence) : on repeint ce qui n'est pas automatique. |
| méthode | `App.build_controls(self)` | 2621 | Barre de lecture : frise, commandes groupees (navigation, lecture, son, affichage, synchro, voix). |
| méthode | `App.responsive_controls(self, force=False)` | 2713 | Barre de lecture etroite : voix, synchro, vitesse et taille passent dans « Réglages de lecture ». |
| méthode | `App.controls_layout(self, level)` | 2726 | — |
| méthode | `App.playback_menu(self)` | 2757 | Commandes repliees de la barre de lecture (fenetre etroite). |
| méthode | `App.apply_split(self, ratio)` | 2793 | Place le separateur : ratio = part de la largeur donnee au lecteur. |
| méthode | `App.remember_split(self)` | 2805 | — |
| méthode | `App.toggle_side(self, show=None)` | 2819 | — |
| méthode | `App.layout_menu(self)` | 2831 | — |
| méthode | `App.orientation_split(self, size)` | 2849 | Part du lecteur adaptee a l'orientation : verticale 42 %, carree 50 %, horizontale 60 %. |
| méthode | `App.save_video_prefs(self)` | 2858 | ---- preferences de GUELAGLOU Video |
| méthode | `App.volume_changed(self)` | 2869 | ---- son : volume, muet, vitesse, piste |
| méthode | `App.toggle_mute(self)` | 2876 | — |
| méthode | `App.speed_changed(self, value)` | 2881 | — |
| méthode | `App.track_changed(self, value)` | 2889 | — |
| méthode | `App.step_sentence(self, step)` | 2904 | ---- navigation par phrase |
| méthode | `App.focus_search(self)` | 2916 | ---- transcription : recherche, copie, correction |
| méthode | `App.search_changed(self)` | 2922 | — |
| méthode | `App.search_step(self, step)` | 2929 | — |
| méthode | `App.copy_text(self, text, message='Copié dans le presse-papiers.')` | 2938 | — |
| méthode | `App.copy_all(self)` | 2943 | — |
| méthode | `App.edit_item(self, index)` | 2954 | Corriger la traduction d'une phrase (gardee dans le cache, utilisee par les exports). |
| méthode | `App.source_toggled(self)` | 3000 | — |
| méthode | `App.zoom_changed(self)` | 3005 | ---- ecran : zoom, cadre, zones de securite |
| méthode | `App.frame_menu(self)` | 3009 | — |
| méthode | `App.safe_menu(self)` | 3017 | — |
| méthode | `App.apply_volume(self)` | 3026 | ---- voix |
| méthode | `App.voice_genre_changed(self)` | 3034 | Phase 1 : voix d'homme / de femme changee (menu ⋯ ou fenetre d'export) ; la voix en direct suit. |
| méthode | `App.voice_genre_menu(self, anchor)` | 3041 | — |
| méthode | `App.speakers_state(self)` | 3059 | ---- Phase 3 (24/12/2026) : DISTINGUER LES PERSONNES QUI PARLENT (moteur-local/locuteurs.py, sherpa-onnx) - start_speakers() : a l'ouverture d'une video (et a la fin de la traduction pour une video en ligne), un fil en arriere-plan lit tout le son (16 kHz), trouve « qui parle quand » et devine le genre de chaque… |
| méthode | `App.speakers_visible(self)` | 3068 | Pastilles affichees ? (reglage actif et personnes trouvees pour cette video) |
| méthode | `App.speaker_genre(self, index)` | 3076 | Genre de la voix pour une phrase (lecture a voix haute) : celui de la personne, sinon None. |
| méthode | `App.speakers_path(self, video=None)` | 3083 | — |
| méthode | `App.save_speakers(self)` | 3086 | Garde les tours de parole, noms et genres a cote de la video. |
| méthode | `App.start_speakers(self, force=False)` | 3097 | Lance la recherche des personnes (fil en arriere-plan) si le reglage le permet. |
| méthode | `App.handle_speakers(self, kind, data)` | 3180 | Resultat du fil « personnes » (dans l'interface). |
| méthode | `App.mark_speakers(self, items)` | 3202 | Met le numero, le nom et le genre de la personne sur des phrases (une correction a la main est gardee). |
| méthode | `App.voice_cache_reset(self)` | 3215 | Les voix deja preparees pour la lecture a voix haute sont refaites avec le genre de chaque personne. |
| méthode | `App.speakers_menu(self, anchor)` | 3221 | — |
| méthode | `App.edit_speaker(self, index)` | 3247 | Clic sur la pastille d'une phrase : renommer, corriger le genre, ou changer la personne de la phrase. |
| méthode | `App.timbre_state(self)` | 3296 | ---- Phase 4 (26/12/2026) : DOUBLAGE AVEC LA VOIX D'ORIGINE (moteur-local/timbre_voix.py, OpenVoice V2) Le reglage est lu au moment de l'export (doublage.build_track -> TimbreKeeper) : chaque phrase doublee prend le timbre de la personne qui la dit (personnes de la Phase 3). Desactive par defaut ; l'activer affiche un… |
| méthode | `App.timbre_menu(self, anchor)` | 3307 | — |
| méthode | `App.isolate_menu(self, anchor)` | 3346 | Phase 2 : isoler la voix de la musique avant d'ecouter un chant (Demucs). |
| méthode | `App.voice_changed(self)` | 3364 | — |
| méthode | `App.voice_line(self, index)` | 3384 | (cle stable, texte a dire, temps disponible) pour une phrase. |
| méthode | `App.voice_on(self)` | 3394 | Vrai si la lecture a voix haute est activee. |
| méthode | `App.prepare_voices(self, position)` | 3397 | Prepare la voix des phrases des 40 prochaines secondes, la plus proche d'abord. |
| méthode | `App.voice_waiting(self, position)` | 3409 | La prochaine phrase commence bientot mais sa voix n'est pas encore prete. |
| méthode | `App.speak_item(self, index)` | 3419 | Lit la phrase qui commence, avec une vitesse adaptee au temps disponible. |
| méthode | `App.shift_sync(self, delta)` | 3433 | Decale les sous-titres et la voix de +/- 0,25 s (boutons Synchro). |
| méthode | `App.configure_ai(self)` | 3441 | ---- IA en ligne |
| méthode | `App.show_ai_state(self)` | 3452 | Met a jour le bouton 'IA en ligne' selon le reglage actif. |
| méthode | `App.language_label(self, code)` | 3458 | ---- Mes travaux (videos deja traduites, gardees meme apres la fermeture : mes_travaux.py) |
| méthode | `App.remember_work(self, opened=False)` | 3465 | Note la video en cours dans « Mes travaux » (position, langues, part traduite). |
| méthode | `App.show_works(self, event=None)` | 3496 | — |
| méthode | `App.resume_work(self, work)` | 3502 | Rouvre un travail : meme video, memes langues et qualite (la traduction deja faite est rechargee telle quelle, sans rien refaire), puis retour a l'endroit ou l'on s'etait arrete. |
| méthode | `App.startup_works(self)` | 3550 | Au demarrage sans video : « Mes travaux » s'ouvre s'il y a deja des videos traduites (reglable). |
| méthode | `App.open_link(self, url='')` | 3578 | Fenetre « Lire une vidéo à partir d'un lien » (connexion Internet necessaire). |
| méthode | `App.paste_link(self, event=None)` | 3589 | Ctrl+V sur la fenetre (hors champ de texte) : si le presse-papiers contient un lien, on l'ouvre. |
| méthode | `App.choose(self)` | 3603 | — |
| méthode | `App.stop_media(self)` | 3610 | Arrete le son, l'image et la traduction de la video en cours. |
| méthode | `App.open(self, path)` | 3642 | Ouvre une video : lecture, cache des traductions, demarrage de la traduction. |
| méthode | `App.start_transcriber(self)` | 3711 | Demarre la reconnaissance + traduction avec les reglages choisis. |
| méthode | `App.ask_lyrics(self)` | 3728 | Traduction connue d'un chant (collee par l'utilisateur) : chaque ligne reconnue est remplacee par la ligne de reference qui dit la meme chose (refrains compris). Gardee a cote de la video (<video>.paroles.txt). |
| méthode | `App.song_active(self, title=None)` | 3773 | — |
| méthode | `App.song_menu(self, anchor)` | 3779 | — |
| méthode | `App.offer_song_redo(self, video)` | 3793 | Chanson traduite avec un ancien mode chant : propose de la refaire (des vers pouvaient manquer). |
| méthode | `App.redo_translation(self)` | 3815 | Retraduit la video depuis le debut (apres une mise a jour de GUELAGLOU, ou une traduction ratee). |
| méthode | `App.settings_changed(self)` | 3831 | Un reglage a change (langue, qualite) : on relance la traduction. |
| méthode | `App.stop_transcriber_only(self)` | 3851 | Arrete seulement la traduction, sans couper la video. |
| méthode | `App.load_cache(self)` | 3862 | Recharge les traductions deja faites pour cette video. |
| méthode | `App.save_cache(self, force=False)` | 3889 | Sauvegarde les traductions (au plus toutes les quelques secondes, sauf force=True). |
| méthode | `App.open_export(self)` | 3911 | Ouvre la fenetre « Apercu de la traduction » (styles, apercu, correction, MP4 incruste). |
| méthode | `App.export_center(self)` | 3938 | « Exporter ma video » : centre d'exportation (lot 4) ; en attendant, sous-titres + texte. |
| méthode | `App.export(self, silent=False)` | 3951 | Exporte les sous-titres (.srt) et le texte (.txt). |
| méthode | `App.toggle(self)` | 3983 | ---- lecture |
| méthode | `App.key_toggle(self, event)` | 3998 | Barre espace = lecture / pause. |
| méthode | `App.update_play_button(self)` | 4004 | — |
| méthode | `App.seek(self, at)` | 4009 | Saute a la position 'at' (secondes) : son, image et traduction suivent. |
| méthode | `App.timeline_drag(self, dragging)` | 4027 | — |
| méthode | `App.timeline_seek(self, at)` | 4030 | — |
| méthode | `App.jump(self, delta)` | 4035 | Avance ou recule de 'delta' secondes. |
| méthode | `App.transcript_click(self, index)` | 4040 | Clic sur une phrase du texte : la video va a cet endroit. |
| méthode | `App.render_item(self, index)` | 4044 | — |
| méthode | `App.rebuild_transcript(self)` | 4048 | Redessine toute la transcription (apres changement de mode ou de taille). |
| méthode | `App.resized(self, event=None)` | 4055 | La fenetre a change de taille : on adapte l'image. |
| méthode | `App.fit_picture(self)` | 4062 | Calcule la taille de l'image pour remplir l'ecran sans deformer (x zoom). |
| méthode | `App.font_step(self, delta)` | 4084 | Agrandit / reduit les sous-titres (- / +), 0 = taille d'origine. |
| méthode | `App.toggle_fullscreen(self, state=None)` | 4091 | Plein ecran (touche F11 ou bouton). |
| méthode | `App.tick(self)` | 4105 | ---- boucle d'affichage |
| méthode | `App.tick_inner(self)` | 4112 | — |
| méthode | `App.is_covered(self, at)` | 4169 | Vrai si la position est deja traduite. |
| méthode | `App.show_subtitle(self, force=False)` | 4175 | Affiche le sous-titre correspondant a la position de lecture (+ decalage de synchro). |
| méthode | `App.clear_subtitle(self)` | 4222 | — |
| méthode | `App.live_style(self)` | 4229 | Style regle dans « Aperçu de la traduction » (garde dans styles_perso.json), relu seulement s'il change. |
| méthode | `App.update_words(self, position)` | 4240 | Style « Réseaux sociaux » : groupe de mots en cours, le mot prononce dans sa couleur (comme a l'export). |
| méthode | `App.styled_subtitle(self, text)` | 4263 | Sous-titre dessine avec le style de l'apercu (police, couleurs, degrade, contour, fond, majuscules), a la taille choisie avec - / + . Renvoie False si aucun style d'apercu n'existe. |
| méthode | `App.show_subtitle_text(self, text, start=None, end=None, position=None)` | 4304 | Affiche le sous-titre en entier : si la phrase est trop longue pour 2 lignes a la taille choisie, la police est reduite un peu pour cette phrase (jamais de ligne coupee sous l'image). |
| méthode | `App.highlight(self, index)` | 4342 | Met en valeur la carte de la phrase en cours et fait defiler la liste (sauf si l'utilisateur lit ailleurs). |
| méthode | `App.scroll_to(self, index)` | 4346 | — |
| méthode | `App.manual_scroll(self, event=None)` | 4350 | L'utilisateur fait defiler lui-meme : on arrete de suivre et on montre le bouton 'Suivre la lecture'. |
| méthode | `App.resume_follow(self)` | 4356 | Bouton 'Suivre la lecture' : le texte suit a nouveau la video. |
| méthode | `App.show_waiting(self, position)` | 4363 | Message 'traduction en cours' quand la video attend la traduction. |
| méthode | `App.apply_fix(self, fix)` | 4372 | Mode chant : un vers deja affiche, mal entendu, est corrige (paroles entendues plusieurs fois). |
| méthode | `App.line_pieces(item)` | 4394 | Morceaux d'une ligne (texte entendu + traduction avant les paroles connues). |
| méthode | `App.set_pieces(self, item, parts)` | 4399 | Refait une ligne a partir de ses morceaux. Avec des paroles connues, la phrase entiere leur est comparee (sinon « tres eleve » deja remplace + « haut et leve » du morceau suivant donnaient le vers deux fois). |
| méthode | `App.join_cut_sentence(self, item, index)` | 4416 | Phrase coupee en deux par deux passages de traduction differents (la traduction a rattrape la lecture) : les deux morceaux sont reunis en une seule ligne (sous-titres et voix sans cassure). Vrai si reunie. |
| méthode | `App.add_item(self, item, save=True)` | 4446 | — |
| méthode | `App.poll(self)` | 4475 | Lit regulierement les evenements envoyes par le Transcriber. |
| méthode | `App.handle(self, kind, data)` | 4505 | Traite un evenement (ligne, progression, langue detectee, erreur). |
| méthode | `App.draw_coverage(self)` | 4545 | Frise : parties deja traduites ; texte de progression sous la transcription. |
| méthode | `App.refresh_app(self)` | 4564 | Bouton « Actualiser » (F5) : tout est recharge dans la meme fenetre, sans quitter le logiciel (video, traduction en cours, voix, sous-titres, barre d'outils, vocabulaire appris). |
| méthode | `App.restart_app(self)` | 4609 | Redemarrage complet (Ctrl+F5 ou menu « ⋯ ») : utile apres une mise a jour du logiciel. Sauvegarde, ferme et relance GUELAGLOU Video, puis rouvre la video au meme endroit. |
| méthode | `App.resume_after_refresh(self, initial)` | 4645 | Au demarrage apres « Actualiser » : revient a la position de lecture (et relance la lecture si elle tournait). |
| méthode | `App.close(self)` | 4674 | Ferme proprement (arrete les fils, sauvegarde, supprime les fichiers temporaires). Fermeture (croix de la fenetre, Alt+F4). Revue le 24/12/2026 : elle ne peut plus rester bloquee. 1. Un garde-fou arrete le logiciel si la fermeture dure plus de CLOSE_TIMEOUT secondes. 2. La fenetre disparait tout de suite… |
| fonction | `main()` | 4732 | Point d'entree : Polyglot Video.exe lance ce fichier (eventuellement avec une video en argument). |

### `video-locale/rendu_format.py`

```text
GUIDE -- formats de sortie et cadrage : logique COMMUNE a l'apercu et a l'export (meme resultat garanti).
 - DESTINATIONS : prereglages (TikTok, Reels, YouTube, ordinateurs, televisions...) avec leurs dimensions.
 - RATIOS / RESOLUTIONS : choix independants ; output_size() calcule les dimensions reelles (paires).
 - FRAMINGS : ajuster (bandes), remplir (recadrage central), manuel (zoom + position), intelligent
   (suit le mouvement du sujet), arriere-plan flou / colore / degrade, etirement (deconseille).
 - Framer : transforme une image de la video source en image du format de sortie (numpy RGB).
 - SubjectTracker : analyse rapide de la video (petites images) pour le recadrage intelligent.
 - SAFE_ZONES : marges que les boutons des plateformes recouvrent (sous-titres places en dehors).
 - text_layout() : adapte les sous-titres (taille, caracteres par ligne, marges) au cadre de sortie.
Aucune dependance nouvelle : Pillow + numpy (deja installes).
```

*Formats, resolutions et cadrage de GUELAGLOU Video (apercu et export).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `even(value)` | 89 | — |
| fonction | `ratio_value(key, custom=None)` | 93 | — |
| fonction | `output_size(src_w, src_h, ratio=None, resolution=None, orientation=None, custom=None)` | 100 | Dimensions reelles de sortie (paires). ratio : largeur/hauteur (None = celui de la source) ; resolution : hauteur du « p » (cote court) ou None ; orientation : 'portrait' / 'paysage' / None (celle du ratio) ; custom : (w, h) impose. |
| fonction | `describe_ratio(w, h)` | 125 | — |
| **classe** | **Framer** | 141 | Image source (numpy RGB) -> image de sortie (numpy RGB, out_w x out_h) selon le cadrage. params : zoom (1 = remplit le cadre ; < 1 en mode manuel = image plus petite que le cadre, avec un fond), x / y (-1 a 1 : position), fond (manuel dezoome : "blur", "color" ou "gradient"), color, color2 (degrade), blur (force du… |
| méthode | `Framer.__init__(self, src_w, src_h, out_w, out_h, mode='fit', params=None)` | 147 | — |
| méthode | `Framer.identity(self)` | 153 | — |
| méthode | `Framer.content_box(self)` | 157 | (x, y, w, h) de la zone d'image video dans le cadre de sortie (pour les modes « fit »). |
| méthode | `Framer._resize(self, image, w, h)` | 163 | Redimensionne avec swscale (FFmpeg, via PyAV : rapide, surtout en 4K / 8K), sinon Pillow. |
| méthode | `Framer._cover(self, image, zoom=1.0, fx=0.0, fy=0.0)` | 177 | Remplit le cadre (avec zoom) ; fx / fy de -1 (gauche/haut) a 1 (droite/bas). On decoupe d'abord la partie visible dans l'image source, puis on la met a la taille de sortie (beaucoup plus rapide que d'agrandir toute l'image). |
| méthode | `Framer._backdrop(self, image)` | 191 | — |
| méthode | `Framer.apply(self, image, t=0.0)` | 220 | — |
| méthode | `Framer._visible_fraction(self)` | 267 | Part de la largeur de la source visible quand on remplit le cadre (recadrage intelligent). |
| fonction | `_rgb(value)` | 273 | — |
| **classe** | **SubjectTracker** | 280 | Repere ou se trouve le sujet (horizontalement) en analysant de petites images de la video : mouvement d'une image a l'autre + details (contours), puis lissage sur ~1,5 s pour un cadre stable. Si OpenCV et le modele YuNet sont installes, les VISAGES detectes par IA guident le cadre en priorite ; sinon (ou sans visage)… |
| méthode | `SubjectTracker.__init__(self)` | 288 | — |
| méthode | `SubjectTracker._face_x(self, frame)` | 300 | Centre horizontal (0..1) des visages, pondere par leur taille ; None si aucun visage. |
| méthode | `SubjectTracker.analyse(self, video, progress=None, cancel=None, start=0.0, end=None, step=0.2)` | 314 | — |
| méthode | `SubjectTracker._smooth(self, window=1.5)` | 355 | — |
| méthode | `SubjectTracker.__call__(self, t)` | 367 | — |
| fonction | `text_layout(style, out_w, out_h, safe=None, auto=True, content_box=None)` | 383 | Reglages des sous-titres adaptes au cadre de sortie. Renvoie (style adapte, marges). - auto : caracteres par ligne et taille recalcules pour la largeur reelle (le texte ne deborde jamais) ; sinon les reglages de l'utilisateur sont gardes tels quels (seule la taille suit la resolution, en %). - safe : zone de securite… |

### `video-locale/source_lien.py`

```text
GUIDE -- « Lire en ligne » : une video d'un lien est lue SANS etre enregistree sur le PC.
 - Un petit fichier « <titre> [id].lien » (quelques Ko, JSON) remplace la video : adresses directes de l'image et
   des pistes son (une par langue : originale, doublages du site), sous-titres du site, duree, taille.
   Il est range dans %LOCALAPPDATA%\GUELAGLOU\liens, avec la traduction (<...>.lien.polyglot.json).
 - Lecture : yt-dlp recoit l'image et le son au fil de l'eau dans un dossier TEMPORAIRE (%TEMP%\GUELAGLOU-liens),
   la lecture commence des que les premieres secondes sont arrivees, et tout est EFFACE quand on ferme la video ou
   GUELAGLOU (rien ne reste sur le disque). Lire directement le flux avec FFmpeg ne marche pas avec YouTube
   (les sauts dans la video restent bloques), d'ou ce choix.
 - open_media(path, "video"|"audio", track) / ensure(...) : attend que le passage demande soit arrive.
 - probe / audio_tracks : comme pour un fichier, mais lus dans le .lien (aucun telechargement).
 - site_subtitles(...) : sous-titres du site (ecrits par l'auteur, ou automatiques) recuperes en texte (quelques Ko).
   18/12/2026 : gardes 7 jours dans %LOCALAPPDATA%\GUELAGLOU\sous_titres_site (une video rouverte ne redemande
   rien au site) ; si le site repond « 429 » (trop de demandes), plus aucune demande pendant PAUSE_SITE secondes
   (exception SiteBusy) : insister prolongeait le blocage de YouTube.
 - local_copy(...) : pour EXPORTER, copie temporaire dans %TEMP%\GUELAGLOU-liens, effacee apres l'export
   et a la fermeture (cleanup_temp).
 - trim_saved(...) : mode « Enregistrer sur le PC » : Videos\GUELAGLOU - liens limite en taille (les plus anciennes
   sont effacees en premier).
```

*Lecture en ligne (sans enregistrement) des videos d'un lien, et menage des copies.*

Réglages : `SITE_CACHE` (l. 34) — sous-titres deja recus du site (texte, quelques Ko chacun) ; `PAUSE_SITE` (l. 36) — secondes sans demande au site apres un « 429 » ; `_SESSION` (l. 249) — numero de la reception en cours (change a chaque arret) ; `_LINKED` (l. 250) — id(conteneur PyAV) -> (lien, nature, piste)

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| **classe** | **SiteBusy** | 40 | Le site (YouTube...) limite le nombre de demandes (erreur HTTP 429) : il faut patienter. |
| fonction | `site_busy_remaining()` | 44 | Secondes avant de pouvoir redemander quelque chose au site (0 = tout de suite). |
| fonction | `is_link(path)` | 49 | — |
| fonction | `load(path)` | 53 | — |
| fonction | `_save(path, data)` | 57 | — |
| fonction | `_headers(fmt, raw)` | 63 | — |
| fonction | `_expire(url)` | 69 | — |
| fonction | `_codec_rank(vcodec)` | 74 | Decodage le plus leger d'abord : H.264, puis VP9, puis le reste (AV1 est lourd sans carte recente). |
| fonction | `choose(raw, height)` | 80 | Choisit, dans la reponse de yt-dlp, l'image (hauteur <= height) et toutes les pistes son par langue. |
| fonction | `create(raw, height)` | 138 | Ecrit le fichier .lien d'une video (rien n'est telecharge). Renvoie son chemin. |
| fonction | `refresh(path)` | 153 | Redemande des adresses neuves au site (elles expirent) en gardant la meme qualite. |
| fonction | `_fresh(path)` | 163 | — |
| fonction | `_options(headers)` | 171 | — |
| **classe** | **Feed** | 182 | Reception au fil de l'eau d'une piste (image ou son) dans le dossier temporaire, par yt-dlp. |
| méthode | `Feed.__init__(self, link, kind, track)` | 185 | — |
| méthode | `Feed._run(self, args)` | 206 | — |
| méthode | `Feed.file(self)` | 229 | — |
| méthode | `Feed.available(self)` | 233 | Secondes deja recues (estimation prudente). |
| méthode | `Feed.stop(self)` | 239 | — |
| fonction | `feed(link, kind, track=0)` | 253 | — |
| fonction | `ensure(link, kind, until, track=0, stop=None, timeout=None)` | 265 | Attend que le passage [0, until] soit arrive ; renvoie le fichier temporaire. |
| fonction | `progress_of(link)` | 285 | (fraction recue de l'image, fraction recue du son) pour l'affichage. |
| fonction | `_open_growing(link, kind, until, track, stop=None)` | 291 | Ouvre le fichier temporaire ; tant que son en-tete n'est pas complet (debut de la reception), on reessaie. |
| fonction | `open_media(path, kind='video', track=0, until=3.0, stop=None)` | 305 | Conteneur PyAV : fichier local, ou fichier temporaire d'une video en ligne (attend les premieres secondes). |
| fonction | `linked(container)` | 315 | — |
| fonction | `reopen(container, until, stop=None)` | 319 | Pour un conteneur d'une video en ligne : attend le passage voulu et rouvre le fichier (qui a grandi). |
| fonction | `fresh(container, kind_until)` | 332 | Conteneur neuf (non enregistre) sur le fichier temporaire, une fois le passage voulu arrive. |
| fonction | `feed_done(container)` | 339 | — |
| fonction | `stop_feeds()` | 346 | Arrete les receptions en cours et efface leurs fichiers (video fermee). |
| fonction | `_remove_later(folders)` | 367 | Windows garde un fichier verrouille tant qu'un lecteur l'a ouvert : on reessaie pendant quelques secondes (fil non « daemon » : GUELAGLOU attend la fin du menage avant de se fermer). |
| fonction | `probe(path)` | 385 | — |
| fonction | `audio_tracks(path)` | 400 | — |
| fonction | `dub_info(path, language)` | 414 | (numero de piste, doublage automatique ?) du doublage du site dans cette langue, ou None. |
| fonction | `dub_tracks(path)` | 422 | {langue: numero de piste} des doublages proposes par le site. |
| fonction | `parse_vtt(text, automatic=False)` | 429 | Sous-titres WebVTT -> [{start, end, text}] (balises retirees). automatic : sous-titres automatiques de YouTube, ou chaque bloc repete la ligne precedente (« karaoke ») ; on ne garde que la ligne nouvelle. |
| fonction | `site_subtitles(page, language, automatic=False)` | 469 | Recupere les sous-titres du site dans une langue (texte seulement, quelques Ko). [] si absents. Deja recus depuis moins de SITE_CACHE_DAYS jours : relus sur le disque, sans rien demander au site. Le site limite les demandes (429) : SiteBusy, et aucune nouvelle demande pendant PAUSE_SITE secondes. |
| fonction | `local_copy(path, progress=None, cancel=None)` | 518 | Fichier video local d'un .lien, pour l'export : on attend la fin de la reception (image + son d'origine), puis on les assemble dans le dossier temporaire (efface apres l'export). |
| fonction | `clip_copy(path, start, end, progress=None, cancel=None)` | 549 | Petit passage [start, end] d'une video en ligne dans un fichier local (pour la previsualisation d'export) : on attend seulement que ce passage soit arrive, sans attendre toute la video. Les temps d'origine sont gardes. |
| fonction | `forget_copies()` | 602 | Efface les copies temporaires faites pour l'export. |
| fonction | `cleanup_temp()` | 612 | Au demarrage et a la fermeture : plus aucune copie temporaire ne reste sur le disque. |
| fonction | `saved_size()` | 619 | — |
| fonction | `trim_saved(limit_bytes, keep=None)` | 624 | Mode « Enregistrer sur le PC » : garde le dossier sous la limite en effacant les videos les plus anciennes. |

### `video-locale/sous_titres_video.py`

```text
GUIDE -- sous-titres deja presents dans une video (Phase 3 : lecture de texte sur image).
 - find_files() / read_tracks() : fichier .srt / .vtt pose a cote de la video, ou piste de sous-titres du fichier.
 - detect_burned() : regarde 8 images reparties dans la video : y a-t-il des sous-titres incrustes ?
 - read_burned()   : lit tous les sous-titres incrustes avec l'OCR de Windows (Windows.Media.Ocr, fourni
                     avec Windows : aucun composant en plus). Les lettres blanches au contour sombre sont
                     isolees avant la lecture (isoler) ; plusieurs images du meme sous-titre « votent ».
 - align()         : associe ces sous-titres aux phrases reconnues par GUELAGLOU (par leurs horaires).
 - same_language() : les sous-titres sont-ils dans la langue parlee (transcription) ou traduits ?
Resultat : une liste de « cues » [{start, end, text}].
```

*Sous-titres deja presents dans une video : fichier, piste ou incrustes (OCR de Windows).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `_parse_time(value)` | 28 | — |
| fonction | `parse_srt(text)` | 41 | SRT ou WebVTT -> cues. |
| fonction | `register_written(paths)` | 60 | Note les fichiers ecrits par GUELAGLOU (chemin, taille) : ils ne seront jamais pris pour de vrais sous-titres. |
| fonction | `written_by_glou(path)` | 79 | — |
| fonction | `glob_escape(text)` | 87 | Echappe [ ] * ? dans un nom de fichier pour glob. |
| fonction | `find_files(video, own_texts=())` | 92 | Fichiers de sous-titres poses a cote de la video, sauf ceux ecrits par GUELAGLOU lui-meme. |
| fonction | `read_tracks(video)` | 125 | Pistes de sous-titres texte contenues dans le fichier video : [(langue, cues)]. |
| fonction | `isoler(img, scale=2)` | 159 | Garde seulement le texte clair entoure d'un contour sombre (sous-titres) : texte noir sur blanc. Les panneaux, logos et decors (texte sans contour noir) disparaissent. |
| **classe** | **WindowsOCR** | 176 | OCR de Windows, garde ouvert pendant toute la lecture (un seul PowerShell). |
| méthode | `WindowsOCR.__init__(self, language='fr')` | 179 | — |
| méthode | `WindowsOCR.read(self, path)` | 192 | — |
| méthode | `WindowsOCR.close(self)` | 199 | — |
| **classe** | **RapidReader** | 211 | Second lecteur : RapidOCR (Apache-2.0, modeles ONNX PaddleOCR « latin »). Sert seulement quand la lecture de Windows a l'air abimee. Absent ou en erreur : GUELAGLOU garde la lecture de Windows (aucune difference). |
| méthode | `RapidReader.get(cls)` | 218 | — |
| méthode | `RapidReader.read(cls, image)` | 232 | Texte d'une image PIL (lignes de haut en bas), ou None si RapidOCR est indisponible. |
| fonction | `clean(text)` | 259 | Nettoie une lecture : signes parasites, espaces, apostrophes francaises oubliees par l'OCR. |
| fonction | `_weirdness(text)` | 270 | Plus c'est haut, plus la lecture a l'air abimee (melange de casse, chiffres dans les mots...). |
| fonction | `_similar(a, b)` | 278 | — |
| fonction | `read_frames(video, times, region=(0.55, 1.0), width=1600)` | 282 | Images de la bande du bas aux temps donnes : [(t, image PIL)]. |
| fonction | `_ocr_frames(ocr, frames, tmpdir)` | 308 | — |
| fonction | `detect_burned(video, duration, language='fr')` | 341 | Vrai si la video semble avoir des sous-titres incrustes (8 images reparties). |
| fonction | `read_burned(video, duration, language='fr', fps=4.0, progress=None, cancel=None)` | 354 | Lit tous les sous-titres incrustes. Renvoie des cues [{start, end, text}]. |
| fonction | `_word_quality(word)` | 375 | Un mot « propre » : lettres d'un seul tenant, majuscule seulement au debut, pas de chiffre colle. |
| fonction | `vote_words(base, readings)` | 384 | Vote mot a mot : pour chaque mot de la lecture de base, on regarde le mot qui lui correspond dans toutes les autres lectures du meme sous-titre ; la forme la plus frequente (et la plus propre) gagne. |
| fonction | `trim_debris(text)` | 414 | Enleve les debris lus au bord de l'image (« Ill Et voilà », « 1 par les », « r À présent »). |
| fonction | `reliable(text)` | 440 | Vrai si la lecture a l'air propre (on peut l'apprendre) : aucun signe parasite, mots bien formes, pas de lettres accentuees improbables au milieu des mots (ü, ï, ë hors des mots qui les ont vraiment). |
| fonction | `assemble(readings, step)` | 455 | Regroupe les lectures successives d'un meme sous-titre et choisit la meilleure (vote). |
| fonction | `assign(items, cues)` | 492 | Chaque sous-titre va a UNE seule phrase : celle qu'il recouvre le plus (ou la plus proche). Renvoie, pour chaque phrase, la liste des numeros de sous-titres. |
| fonction | `align(items, cues)` | 516 | Texte des sous-titres de la video pour chaque phrase ('' si rien). |
| fonction | `reference_for(items, cues)` | 521 | Pour chaque phrase : (texte de la video, part lue proprement 0..1, tout est propre ?). |
| fonction | `drop_credits(cues)` | 539 | Retire les lignes de credits (« Traducteur : … Relecteur : … ») des sous-titres d'un site. |
| fonction | `estimate_offset(cues, items)` | 544 | Decalage (s) entre les sous-titres d'un site dans la LANGUE PARLEE et les phrases reconnues par GUELAGLOU : on cherche, pour chaque phrase, le sous-titre qui commence pareil ; la mediane des ecarts est le decalage. None si pas assez de reperes (il en faut 3). Sert a recaler les sous-titres traduits du meme site. |
| fonction | `track_offset(cues, spoken)` | 573 | Decalage (s) entre deux pistes de sous-titres du meme site (traduite / langue parlee) : beaucoup de debuts de sous-titres coincident ; on cherche le decalage qui en fait coincider le plus. 0 si rien de net. |
| fonction | `shifted(cues, offset)` | 598 | Copie des sous-titres decales : un sous-titre a t passe a t - offset. |
| fonction | `same_language(references, originals)` | 603 | Vrai si les sous-titres sont dans la langue parlee (ce sont alors une transcription, pas une traduction). |

## direct-locale

GUELAGLOU Direct (traduction en direct des réunions).

### `direct-locale/installer_direct.py`

```text
GUIDE -- installe GUELAGLOU Direct (anciennement Polyglot Direct) : paquets (soundcard, python-docx, bibliotheques NVIDIA),
modeles Whisper small et large-v3-turbo, raccourcis Bureau + menu Demarrer.
Lance par INSTALLER_POLYGLOT_DIRECT.vbs. Journal : direct-locale\installation-direct.log
```

*Installation de GUELAGLOU Direct (Internet necessaire une fois).*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `write(message)` | 17 | — |
| fonction | `run(command)` | 22 | — |
| fonction | `shortcuts()` | 28 | — |
| fonction | `main()` | 44 | — |

### `direct-locale/polyglot_direct.py`

```text
GUIDE -- GUELAGLOU Direct (anciennement Polyglot Direct, Phase 6) : traduction EN DIRECT des reunions et des directs, hors ligne.
 - Capture     : son du PC (capture « loopback » de Windows, WASAPI) et/ou micro, avec soundcard.
 - Listener    : decoupe la parole avec la detection de voix Silero (incluse dans faster-whisper),
                 transcrit avec Whisper (carte NVIDIA si possible, gpu.py), traduit avec le moteur Polyglot.
                 Reglages de delai : SILENCE_END (fin de phrase), MAX_SEGMENT (phrase coupee si trop longue).
 - Overlay     : fenetre flottante transparente, toujours au premier plan, deplacable (poignee ⠿)
                 et redimensionnable (coin ◢). Memes styles que la video traduite (export_video.py).
 - App         : fenetre de commande (source, langues, qualite, style, Demarrer / Pause / Arreter,
                 transcription), enregistrement final en .txt et .docx avec l'heure de chaque phrase.
Licences : soundcard (BSD-3), faster-whisper (MIT), Silero VAD (MIT), python-docx (MIT), Pillow (MIT-CMU).
```

*GUELAGLOU Direct : sous-titres traduits en direct au-dessus de n'importe quelle application.*

Réglages : `RATE` (l. 40) — frequence attendue par Whisper ; `SILENCE_END` (l. 41) — secondes de silence qui terminent une phrase ; `MAX_SEGMENT` (l. 42) — une phrase plus longue est envoyee quand meme (delai maximal) ; `KEY` (l. 43) — 010101"         # couleur rendue transparente dans la fenetre flottante

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `log(message)` | 50 | — |
| **classe** | **LanguageBox** | 61 | Liste deroulante de langues ou l'on peut TAPER pour chercher (« fra », « swa », « arabe »...). table = [(nom, code)]. Taper filtre la liste (la fleche l'ouvre) ; Entree ou la sortie du champ choisit la premiere langue trouvee ; un texte qui ne correspond a rien remet la langue d'avant. .code() renvoie le code de la… |
| méthode | `LanguageBox.__init__(self, master, table, **kw)` | 68 | — |
| méthode | `LanguageBox._plain(text)` | 81 | — |
| méthode | `LanguageBox._matches(self)` | 85 | — |
| méthode | `LanguageBox._filter(self, event)` | 91 | — |
| méthode | `LanguageBox._picked(self, _event=None)` | 96 | — |
| méthode | `LanguageBox._confirm(self, reset=True)` | 100 | — |
| méthode | `LanguageBox.code(self)` | 110 | — |
| **classe** | **AudioService** | 116 | Fil audio unique et permanent : soundcard initialise Windows (COM) dans le fil qui l'importe, donc toutes les captures passent par ce meme fil. Une capture = (source, sortie, evenement stop). |
| méthode | `AudioService.__init__(self)` | 121 | — |
| méthode | `AudioService.get(cls)` | 126 | — |
| méthode | `AudioService.run(self)` | 132 | — |
| méthode | `AudioService.capture(self, source, output, stop)` | 141 | — |
| **classe** | **Capture** | 166 | Demande une capture au fil audio (son du PC et/ou micro, mono 16 kHz, blocs de 0,1 s). |
| méthode | `Capture.__init__(self, source, output, stop)` | 169 | — |
| méthode | `Capture.start(self)` | 172 | — |
| méthode | `Capture.join(self, timeout=None)` | 175 | — |
| **classe** | **_Finished** | 181 | Fin normale de l'ecoute (erreur de capture deja signalee). |
| **classe** | **Listener** | 185 | Decoupe la parole, transcrit, traduit ; envoie ("phrase", dict) / ("status", texte) a l'interface. |
| méthode | `Listener.__init__(self, audio, events, stop, paused, settings)` | 188 | — |
| méthode | `Listener.emit(self, kind, data)` | 197 | — |
| méthode | `Listener.load(self)` | 200 | — |
| méthode | `Listener.run(self)` | 219 | — |
| méthode | `Listener.step(self, buffer, buffer_time, last_check, vad, get_speech_timestamps)` | 243 | Un bloc de son : ajoute au tampon, detecte la fin d'une phrase, l'envoie a handle(). |
| méthode | `Listener.handle(self, segment, spoken_end)` | 286 | — |
| **classe** | **Overlay** | 346 | Sous-titres flottants : fond transparent, toujours au premier plan. Poignee ⠿ pour deplacer, coin ◢ pour redimensionner. Les clics sur les zones transparentes passent a l'application dessous. |
| méthode | `Overlay.__init__(self, root)` | 350 | — |
| méthode | `Overlay.configure(self, style, target, language, bilingual)` | 374 | — |
| méthode | `Overlay.show(self, original, translation)` | 378 | — |
| méthode | `Overlay.clear(self)` | 394 | — |
| méthode | `Overlay.draw(self)` | 398 | — |
| méthode | `Overlay.overlay_style(self)` | 407 | Style adapte a la fenetre flottante : texte a la taille de la fenetre, centre ; l'ombre douce devient un contour (sur fond transparent, une ombre floue s'afficherait comme un bloc noir). |
| méthode | `Overlay.render(self)` | 419 | Image (PIL) de la fenetre flottante : fond KEY (transparent), sous-titre, poignee et coin. |
| méthode | `Overlay.press(self, event)` | 439 | — |
| méthode | `Overlay.drag(self, event)` | 446 | — |
| méthode | `Overlay.destroy(self)` | 457 | — |
| **classe** | **App** | 466 | — |
| méthode | `App.__init__(self, root)` | 467 | — |
| méthode | `App.build(self)` | 492 | — |
| méthode | `App.style_text(self, t)` | 553 | — |
| méthode | `App.theme_changed(self, t)` | 557 | — |
| méthode | `App.settings(self)` | 563 | — |
| méthode | `App.restyle(self)` | 567 | — |
| méthode | `App.start(self)` | 573 | — |
| méthode | `App.pause(self)` | 598 | — |
| méthode | `App.finish(self)` | 604 | — |
| méthode | `App.poll(self)` | 624 | — |
| méthode | `App.add_line(self, data)` | 648 | — |
| méthode | `App.close(self)` | 657 | — |
| fonction | `save_transcript(phrases, started)` | 665 | Documents\GUELAGLOU Direct\transcription-AAAAMMJJ-HHMM.txt et .docx (heure, original, traduction). |
| fonction | `main()` | 697 | — |

## installation

Installation et installateur des testeurs.

### `installation/construire_installateur.py`

*Fabrique « Installer GUELAGLOU.exe » (pour les testeurs) sur le PC de l'administrateur.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `wanted(path)` | 28 | — |
| fonction | `build_zip(target)` | 35 | — |
| fonction | `find_csc()` | 46 | — |
| fonction | `main()` | 55 | — |

### `installation/installer_testeur.py`

*Installation complete de GUELAGLOU (moteur + Video + Direct) sans fenetre, pour l'installateur .exe.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `say(text)` | 19 | — |
| fonction | `run(args, cwd, env=None)` | 25 | — |
| fonction | `main()` | 39 | — |

### `installation/windows_installer.py`

*Installation utilisateur Windows, interface standard, sans droits admin.*

| Type | Nom et paramètres | Ligne | Rôle |
|---|---|---|---|
| fonction | `copy_distribution(source, destination)` | 15 | Copie les fichiers livrés en préservant modèles, environnements et vocabulaire personnalisé existants. |
| fonction | `installation_lock(folder)` | 45 | Verrouille le dossier moteur pendant sa mise à jour pour éviter d’écraser un moteur actif. |
| fonction | `run_logged(args, cwd, log, env=None)` | 63 | Exécute une commande d’installation et transmet sa sortie au journal de l’interface ; lève une erreur en cas d’échec. |
| fonction | `stop_installed_engine(destination)` | 73 | Arrête uniquement les processus launcher.py/server.py appartenant au dossier choisi. |
| fonction | `install(destination, startup, log)` | 98 | Installe ou met à jour le dossier choisi, vérifie bibliothèques et modèles, crée les raccourcis puis demande le démarrage. |
| fonction | `main()` | 168 | — |

## extension

Extension Chrome GUELAGLOU. Les fichiers HTML (`popup.html`, `ia.html`) sont lisibles et se modifient directement.

- `extension/background.js` — **minifié** (13 Ko sur 1 ligne) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

### `extension/chunks/modulepreload-polyfill.js`

Fonctions : `s` (l. 1)

- `extension/chunks/output.js` — **minifié** (2 Ko sur 1 ligne) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

- `extension/content.js` — **minifié** (36 Ko sur 59 lignes) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

### `extension/glou-theme.js`

```text
GUIDE -- apparence de l'extension GUELAGLOU (meme calcul que video-locale/glou_theme.py).
- PALETTES : les 10 palettes (5 teintes, de la plus foncee a la plus claire).
- Le choix (palette + sombre/clair) est garde dans localStorage["glou-theme"] et partage
par popup.html et ia.html. Les couleurs sont posees en variables CSS (--glou-bg, --glou-accent...)
utilisees par glou-theme.css.
- Si la page contient un element #glou-appearance, le choix de palette y est affiche.
```

Fonctions : `rgb` (l. 23), `hex` (l. 24), `mix` (l. 25), `lum` (l. 26), `contrast` (l. 27), `chroma` (l. 28), `readable` (l. 29), `atLum` (l. 35), `m` (l. 39), `tokens` (l. 45), `load` (l. 79), `apply` (l. 87), `save` (l. 98), `renderPicker` (l. 104)

### `extension/ia.js`

```text
Page « IA en ligne » de l'extension Polyglot : dialogue avec le moteur local (127.0.0.1).
Affiche l'etat de la connexion au moteur en haut de la page.
Ouvre la connexion WebSocket au moteur local ; reconnexion automatique s'il redemarre.
Envoie un message 'cloud.*' au moteur et attend sa reponse (Promise), reliee par 'id'.
```

Fonctions : `setState` (l. 11), `connect` (l. 17), `request` (l. 35), `section` (l. 49), `values` (l. 52), `say` (l. 64), `applyProvider` (l. 71), `fill` (l. 95), `busy` (l. 121)

### `extension/langues-recherche.js`

```text
GUIDE -- GUELAGLOU (extension) : recherche par nom dans les listes de langues du panneau (18/12/2026).
Le panneau propose maintenant les 203 langues de NLLB-200. Ce petit script, NON minifie, ajoute un champ
« Rechercher une langue » au-dessus des listes #source et #target de popup.html :
- taper « fra », « swa », « arabe »... cache les langues qui ne correspondent pas (accents ignores) ;
- Entree choisit la premiere langue trouvee et previent popup.js (evenement « change ») ;
- la langue deja choisie reste toujours visible.
Il ne touche pas aux fichiers minifies (popup.js, background.js...) : il change seulement l'affichage
des listes et la valeur choisie, comme si l'utilisateur avait clique dans la liste.
Le signe 🎤 apres un nom = la voix de cette langue peut etre reconnue par le moteur local (Whisper).
Minuscules sans accents : « Éwé » -> « ewe ».
groupes vides caches eux aussi
```

Fonctions : `plain` (l. 14), `addSearch` (l. 18), `filter` (l. 29)

- `extension/offscreen.js` — **minifié** (12 Ko sur 1 ligne) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

- `extension/page.js` — **minifié** (3 Ko sur 1 ligne) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

- `extension/popup.js` — **minifié** (16 Ko sur 1 ligne) : illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.

