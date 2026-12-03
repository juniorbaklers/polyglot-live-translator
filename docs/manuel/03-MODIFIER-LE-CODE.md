# Modifier le code sans se perdre

## Où se trouve le code actif ?

| Dossier / fichier | Rôle | Modifier ici pour… |
|---|---|---|
| `apps/extension/popup.html` | Structure et style du panneau | Libellés, ordre des champs, boutons et couleurs du panneau. |
| `apps/extension/src/popup.ts` | Réglages, glossaire et commandes utilisateur | Enregistrer une préférence ou déclencher une action depuis le panneau. |
| `apps/extension/src/background.ts` | Coordination des onglets et sessions | Démarrage, arrêt, diagnostic, exclusion entre page et vidéo. |
| `apps/extension/src/offscreen.ts` | Audio, WebSocket et lecture WAV | Durée des segments, délais, arrêt et surcharge. |
| `apps/extension/src/connection.ts` | Diagnostic de connexion | États « arrêté », « ancien », « connecté », sans prendre de session. |
| `apps/extension/src/content.ts` | Fenêtre de sous-titres et texte complet | Taille, historique, relecture, corrections, export TXT/SRT. |
| `apps/extension/src/page.ts` | Traduction du texte de page | Éléments exclus, restauration, limite de passages. |
| `apps/extension/src/page_client.ts` | Connexion de page hors écran | Délais des requêtes, propriétaire de session et fermeture. |
| `apps/extension/src/output.ts` | Sortie texte et voix | Lire ou afficher selon le mode choisi, file vocale. |
| `apps/extension/src/study.ts` | Résumé et quiz extractifs | Sélection des phrases et questions. |
| `apps/extension/src/builtin_terms.ts` | Glossaire IA intégré | Termes livrés par défaut. |
| `apps/extension/public/manifest.json` | Déclaration Chrome/Edge | Version, permissions et points d’entrée. |
| `apps/local-engine/server.py` | Protocole local | Messages, limites, file ordonnée et diagnostic. |
| `apps/local-engine/engine.py` | Reconnaissance et traduction | Finalisation, contexte, corrections, reconnaissance incertaine. |
| `apps/local-engine/local_translate.py` | Adaptateur Argos léger | Tokenisation, CTranslate2 et langues pivots. |
| `apps/local-engine/caption_buffer.py` | Sous-titres du lecteur | Assemblage des révisions et pauses. |
| `apps/local-engine/resources.py` | CPU/RAM et choix Whisper | Seuils tiny/base/small et limites de threads. |
| `apps/local-engine/preferences.py` | Validation des options et domaines | Nouveau réglage autorisé ou vocabulaire de domaine. |
| `apps/local-engine/languages.py` | Codes et paires des modèles | Langue disponible, paires à installer et textes de contrôle. |
| `apps/local-engine/terminology.py` | Glossaire multilingue | Validation, priorité du domaine et termes imposés. |
| `apps/local-engine/contextual_translation.py` | Contexte classique | Utilisation bornée des phrases précédentes. |
| `apps/local-engine/translation_checks.py` | Contrôles heuristiques | Nombres et négations, avec tests contre les faux positifs. |
| `apps/local-engine/ai_experts.py` | Ollama local | Prompts, modèle choisi, délais et repli classique. |
| `apps/local-engine/african_translation.py` | NLLB et baoulé | Routes, modèles et contrôle mémoire. |
| `apps/local-engine/neural_voice.py` | Piper | Voix locales et génération WAV. |
| `apps/local-engine/install_*.py` | Installations facultatives | Téléchargement des modèles, voix et précision. |
| `apps/local-engine/startup.py` | Verrou interprocessus | Protection contre deux moteurs du même dossier. |
| `apps/local-engine/launcher.py` | Lancement caché | Journal rotatif et erreurs visibles. |
| `apps/local-engine/runtime_tools.py` | Maintenance sans dépendance | Choix du Python, démarrage, redémarrage et rapport. |
| `apps/local-engine/auto_start.py` | Raccourci de démarrage Windows | Activation et retrait pour le compte courant. |
| `scripts/windows_installer.py` | Interface d’installation | Copie préservant les modèles, dépendances, contrôles et boutons. |
| `scripts/package_extension.py` | Archive distribuée | Fichiers livrés, guide et manuel hors ligne. |
| `scripts/build_documentation.py` | Documentation générée | Index des fonctions et version HTML du manuel. |
| `apps/local-engine/benchmark.py`, `validate_translation.py` | Mesures | Comparaison à une référence audio, contrôles texte et rapports. |

La référence générée liste aussi les autres utilitaires et le code Tauri historique. Les fichiers `dist` et les archives `release` anciennes sont des sorties, pas les sources à éditer.

## Exemple 1 — changer une couleur ou un texte

Ouvrez `apps/extension/popup.html` dans VS Code. Modifiez le libellé ou la règle CSS ciblée, enregistrez puis exécutez `pnpm build:extension`. Rechargez l’extension et actualisez la page. Changer uniquement `dist/popup.html` serait écrasé à la compilation suivante.

## Exemple 2 — ajouter un vocabulaire technique

Pour votre usage, ajoutez-le dans le glossaire de l’extension : aucun changement de code. Pour le livrer à tous, modifiez `builtin_terms.ts`, en gardant les directions de langues et domaines. Pour aider la reconnaissance d’un sigle mal entendu, utilisez `VOCABULAIRE.txt` ou le vocabulaire du sujet dans `preferences.py`. Reconnaissance et traduction sont deux étapes distinctes.

## Exemple 3 — ajouter une préférence

1. Ajoutez le champ dans `popup.html`.
2. Chargez et enregistrez sa valeur dans `popup.ts`.
3. Ajoutez sa clé à la lecture des réglages dans `background.ts`.
4. Validez son type et ses limites dans `preferences.py`.
5. Appliquez la valeur dans `engine.configure_session` ou dans le composant concerné.
6. Testez la restauration, le transport et une valeur invalide. Documentez le réglage dans `02-FONCTIONS.md`.

## Exemple 4 — ajouter une langue

Ce n’est pas seulement ajouter une option de menu. Vérifiez un modèle compatible et sa licence, les routes directes/pivots dans `languages.py`, l’installateur de modèles, le contrôle `require_languages`, les choix source/cible du panneau, la détection de pistes et les validations de corrections. Vérifiez séparément texte, reconnaissance audio et voix : leur prise en charge peut différer.

## Exemple 5 — diminuer le retard

Dans `offscreen.ts`, un segment dure 3000 ms et la file déclenche une surcharge à six passages en attente. Les diminuer arbitrairement peut produire davantage de calculs et davantage de fragments. Mesurez d’abord les temps `processingMs`, `queueMs` et `responseMs`. Les fenêtres et frontières sont dans `engine.py`, les profils dans `resources.py`. Testez avec une vraie référence parlée, pas uniquement des exemples inventés.

## Commandes de travail

Depuis le dépôt : `pnpm install --frozen-lockfile`, puis `pnpm typecheck`, `pnpm build:extension`, `node --test apps/extension/tests/*.test.mjs` et `python -m unittest discover -s apps/local-engine/tests`. Python doit posséder les dépendances de tests. Les tests d’extension utilisent Node récent capable de charger les fichiers TypeScript de test ; Node 24 est conseillé.

Avant chaque changement, créez une branche Git et un commit de départ. Conservez les modèles et les réglages utilisateurs hors du dépôt. Une documentation de fonction doit expliquer son contrat, son état modifié et ses erreurs utiles, pas répéter chaque ligne du programme.
