# Vérification de la version 1.25 — 3 décembre 2026

## Résultats locaux

- TypeScript : `pnpm typecheck` réussi pour extension, bureau historique et contrats partagés.
- Extension : compilation Vite réussie ; 72 tests passent.
- Python : 129 tests exécutés, 128 passent et 1 intégration de raccourci Windows ignorée sur Linux.
- Documentation : 8 chapitres et référence du code générés ; liens internes du HTML contrôlés, pas de script externe.
- Archive : intégrité ZIP, version du manifest, présence des trois VBS de maintenance, du moteur et du manuel contrôlées ; environnements et modèles exclus.

Le moteur `LocalEngine` a également été démarré sous Linux avec de vraies bibliothèques Argos/CTranslate2, sans modèles installés et sans charger Whisper. Le véritable serveur WebSocket a répondu à la sonde avec version 1.25.0, aucune session occupée et audioReady=false. Ce contrôle vérifie le nouveau démarrage différé, pas la qualité d’une traduction. L’environnement ponctuel de ce contrôle utilisait Python 3.12 et des dépendances disponibles sur l’hôte ; l’installateur Windows cible Python 3.11.

## Non vérifié ici

- Installation graphique, VBS et démarrage automatique sur le PC Windows de l’utilisateur.
- Extension installée dans un Chrome/Edge réel : Chromium n’était pas présent et son téléchargement a été refusé par le réseau d’exécution.
- Reconnaissance/traduction d’une vidéo utilisateur et qualité sémantique dans chaque langue.
- Construction/exécution native de l’ancien bureau Tauri.
- Exécution du workflow GitHub distant : les tests ci-dessus sont locaux.

Les tests utilisent aussi des doubles de modèles pour vérifier les erreurs, l’ordre et les messages sans télécharger de poids. Une suite réussie ne démontre pas une précision de traduction de 100 %.

## À demander après installation

L’utilisateur signale « l’extension s’ouvre mais ne se connecte pas au moteur ». Il faut lire son `diagnostic-polyglot.json` après mise à jour pour confirmer le résultat sur sa machine. La cause exacte de l’installation précédente n’a pas été attribuée sans ce rapport.
