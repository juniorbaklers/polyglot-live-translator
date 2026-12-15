# Architecture et protocole en service

## Deux composants réellement utilisés

L’extension gère le clic utilisateur, le son de l’onglet, le texte des pages et l’affichage. Le moteur Python gère les modèles locaux. Le serveur écoute uniquement `127.0.0.1:47833`. Le protocole actuel reste `polyglot-local-free-v12` ; la version d’application 1.25 ajoute une sonde de diagnostic en lecture seule.

Le service worker `background.ts` coordonne les onglets. Le document `offscreen.html` reste propriétaire des WebSockets, du MediaRecorder et des WAV temporaires. `content.ts` affiche une fenêtre isolée par shadow DOM ; `page.ts` traduit les nœuds de texte du document principal.

Audio : navigateur → fichiers WebM indépendants → base64 JSON → serveur → décodage 16 kHz → Whisper → traduction → mises à jour de sous-titres → texte/voix.

Sous-titres accessibles : piste du lecteur → événements texte avec temps → CaptionBuffer → traduction → affichage.

Pages : nœuds du DOM → une requête texte à la fois → traduction finale → affectation à Text.data, avec conservation de l’original en mémoire de la page.

## Diagnostic et association

La sonde `health.request` renvoie `health.result` avec identifiant moteur, version, disponibilité, occupation, chargement audio et codes classiques installés. Elle ne charge aucun poids, ne réserve pas la session et ne retourne aucun texte traduit. Son origine doit être une extension locale autorisée par le serveur.

Pour traduire, `pair.request` fournit l’identifiant de l’extension, cohérent avec son en-tête Origin `chrome-extension://…`. Le serveur retourne un jeton aléatoire temporaire. Le jeton accompagne les commandes suivantes. Aucun code à recopier ni mot de passe utilisateur n’est demandé. Un seul client associé à la fois possède l’état moteur.

L’association locale empêche une page web ordinaire d’utiliser directement le service. Ce n’est pas une authentification distante ou une protection contre tous les programmes locaux malveillants.

## Principaux messages

| Sens | Type | Champs / effet |
|---|---|---|
| Extension → moteur | `health.request` | Sonde sans jeton et sans session exclusive. |
| Moteur → extension | `health.result` | `engine`, `version`, `ready`, `busy`, `audioReady`, `languages`. |
| Extension → moteur | `pair.request` | `extensionId`, vérifié contre Origin. |
| Moteur → extension | `pair.accepted` / `pair.rejected` | Jeton + identifiant moteur, ou raison du refus. |
| Extension → moteur | `session.start` | `token`, `options` : langues, `inputMode` audio/captions/page et préférences validées. |
| Moteur → extension | `state` | Chargement audio (`loading`), session active (`capturing`), arrêt (`stopped`). |
| Extension → moteur | `audio.chunk` | `sequence`, `mimeType`, `data` base64 ; fichier borné à 2 000 000 octets. |
| Extension → moteur | `text.chunk` | Texte ≤4000 caractères, langue et temps `start < end` pour les pistes. |
| Extension → moteur | `text.flush` | Position du lecteur pour terminer un passage expiré. |
| Extension → moteur | `page.chunk` | Identifiant entier, texte ≤4000 caractères. |
| Moteur → extension | `page.result` | Même identifiant, traduction et avis de relecture éventuels. |
| Moteur → extension | `subtitle` | Texte source/cible, identifiant de phrase, révision, finalisation et temps. |
| Moteur → extension | `audio.ack` | Acquittement, durée de traitement et temps en file. |
| Extension → moteur | `voice.synthesize` | Texte final, langue et identifiant ; une synthèse Piper à la fois. |
| Moteur → extension | `voice.result` | WAV base64 ou erreur vocale. |
| Extension → moteur | `session.reading` | Active ou désactive la traduction des brouillons. |
| Extension → moteur | `session.stop` | Termine le texte reçu et libère l’état de capture. |
| Moteur → extension | `notice` / `error` | Avis de qualité ou erreur compréhensible. |

## Ordre et état

Une file asyncio bornée à huit commandes conserve un seul propriétaire de l’état de reconnaissance/traduction. La synthèse vocale possède une tâche séparée. Fermer un socket ne tue pas arbitrairement une opération native en cours : la file acceptée est vidée avant de libérer le moteur. Les compteurs de génération côté extension empêchent une réponse ancienne de modifier une nouvelle session.

Le modèle Whisper est chargé à la première session audio, dans un thread de travail. Un état `loading` est envoyé ; l’extension laisse jusqu’à 90 secondes pour l’association et l’initialisation. Cela ne garantit pas qu’une machine très lente terminera dans ce délai.

## Données et persistance

Chrome/Edge `storage.local` conserve réglages, glossaire, corrections, taille d’interface et dernière transcription. `storage.session` garde les sessions temporaires. Les jetons restent en mémoire du document hors écran. Les fichiers modèles sont sur disque ; les paquets Argos peuvent être dans le cache utilisateur. `installation.json` mémorise l’environnement du dossier installé. `moteur-auto.log` est limité à deux fichiers d’environ 1 Mo chacun.

Le diagnostic JSON ne recopie pas l’audio ou le journal. Les exports sont créés volontairement par l’utilisateur. L’historique d’une page traduite reste dans le DOM/script et disparaît à la navigation.

## Code Tauri historique

`apps/desktop` contient React, Rust, WASAPI, SQLite et des écrans historiques. Son port 47832 et `packages/shared` décrivent l’ancien protocole avec code. `ai.rs` y retourne des erreurs pour les fonctions payantes désactivées ; ce n’est pas le moteur Python. Les builds anciens `.zip` dans `release` ne sont pas la version 1.25. Le manuel les inventorie pour vous aider à les modifier sans les confondre avec le parcours actuel ; ils n’ont pas été migrés ni validés nativement par cette correction.
