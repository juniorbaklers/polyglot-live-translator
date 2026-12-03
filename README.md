# Polyglot Live Translator — moteur local et extension 1.25

Polyglot traduit les vidéos d’un onglet Chrome/Edge et le texte des pages web avec un moteur Python installé sur le même ordinateur. Aucun abonnement ni appel à une API payante n’est nécessaire pour ce parcours. Les modèles sont téléchargés à l’installation, puis utilisés localement.

**Documentation actuelle : [ouvrir le manuel](docs/manuel/00-LIRE-EN-PREMIER.md).** Il explique les fonctions, le dépannage, chaque module, les fonctions nommées et la façon de modifier le code. Les anciens guides de lots décrivent des étapes historiques ; ils ne remplacent pas ce manuel.

## Installer ou réparer sous Windows

Avec l’archive complète 1.25 : décompressez-la puis ouvrez **INSTALLER_POLYGLOT.vbs**. Pour une mise à jour, choisissez le dossier existant contenant `moteur-local` et `extension`. Arrêtez le moteur du dossier choisi puis installez la mise à jour. Les modèles, environnements et le vocabulaire personnel sont conservés. Python **3.11 64 bits** avec le lanceur `py` est requis.

Dans Chrome/Edge, rechargez l’extension déjà chargée depuis ce dossier, ou choisissez `extension` via Mode développeur → Charger l’extension non empaquetée. Actualisez ensuite la page. Le moteur et l’extension doivent provenir du même paquet.

Le dossier installé propose **DEMARRER_POLYGLOT.vbs**, **REDEMARRER_POLYGLOT.vbs**, **DIAGNOSTIC_POLYGLOT.vbs** et un manuel HTML hors ligne dans `documentation`. Le panneau de l’extension affiche **Vérifier la connexion au moteur**. Le diagnostic ne capture aucun son et n’interrompt pas une autre traduction.

Pour travailler depuis les sources :

```sh
pnpm install --frozen-lockfile
pnpm typecheck
pnpm build:extension
python scripts/package_extension.py
```

L’archive complète est créée dans `artifacts/Polyglot_Complet_1_25.zip`. Elle ne contient pas les modèles volumineux. Depuis les sources, le dossier à charger dans le navigateur est `apps/extension/dist` ; dans l’archive distribuée, il s’appelle `extension`.

## Fonctions actuelles

- Reconnaissance audio anglais, français, espagnol et chinois mandarin avec Faster Whisper.
- Traduction locale classique avec les modèles Argos, exécutés par CTranslate2 léger par défaut.
- Dioula, baoulé et wolof pour le texte, avec modèles facultatifs et qualité expérimentale ; leur audio source direct n’est pas reconnu.
- Sous-titres finalisés ou progressifs, voix locale facultative, coupure de restitution originale, historique et fenêtre redimensionnable.
- Document complet relu, corrections personnelles, exports TXT/SRT et sauvegarde de la dernière session.
- Glossaire multilingue, sujets techniques SIG/FME/IA/DevOps, experts Ollama locaux facultatifs.
- Résumé et quiz extractifs calculés depuis le texte présent.
- Traduction réversible du texte des pages web, sans écraser les formulaires et le code.

Le détail et les limites de chaque fonction sont dans [Fonctions de l’outil](docs/manuel/02-FONCTIONS.md). Les phrases finalisées et les avis heuristiques ne garantissent pas une traduction sans erreur. Les PDF, images et contenus internes/isolés de certains sites ne sont pas traduits.

## Corrections de connexion 1.25

Le serveur peut répondre sans charger Whisper et ne doit plus s’arrêter parce qu’une langue non demandée manque. Le modèle audio est chargé à la première session audio, avec un état visible. Les lanceurs retrouvent `.venv-leger` ou `.venv` ; les anciens marqueurs d’essai ne bloquent plus le démarrage. Les échecs du lanceur caché sont signalés et un rapport de diagnostic peut être ouvert. La réparation vérifie les vrais fichiers modèles au lieu de se fier au seul marqueur d’installation.

Le symptôme utilisateur est une absence de connexion ; la cause précise sur son Windows nécessite encore son diagnostic. Ces changements corrigent des défauts identifiés dans le code, sans prétendre avoir inspecté à distance son ordinateur.

## Où modifier ?

Commencez par la [carte des fichiers et tutoriels](docs/manuel/03-MODIFIER-LE-CODE.md), puis la [référence du code](docs/manuel/06-REFERENCE-CODE.md). Modifiez `apps/extension/src`, jamais les fichiers compilés `dist`. Le moteur est dans `apps/local-engine`, les installateurs et le générateur de paquet dans `scripts`.

Le code **Tauri historique** de `apps/desktop` et `packages/shared` utilise un ancien protocole sur **47832** avec des fonctions IA désactivées. Il est conservé comme source historique et n’est pas le moteur actuel sur **47833**. Les anciennes archives version 1.0 de `release` ne sont pas les livraisons actuelles. La branche `main` n’est pas automatiquement remplacée lorsqu’une branche de correction est publiée.

## Vérifier avant diffusion

```sh
python -m pip install -r apps/local-engine/tests/requirements.txt
python -m unittest discover -s apps/local-engine/tests
pnpm build:extension
node --test apps/extension/tests/*.test.mjs
python scripts/build_documentation.py
python scripts/build_documentation.py --check
python scripts/package_extension.py
```

Node 24 est conseillé pour les tests TypeScript. Les tests locaux incluent des sockets réels et un DOM contrôlé, avec des réponses IA de test lorsque nécessaire. Ils ne prouvent pas la qualité linguistique ni l’installation native Windows. Les étapes de validation réelle sont décrites dans [Tests et distribution](docs/manuel/05-TESTER-ET-DISTRIBUER.md).

Les modèles africains gardent leurs contraintes de RAM/disque à la conversion et leurs licences propres, à examiner avant tout usage commercial. Aucun modèle n’est silencieusement téléchargé pendant la traduction.
