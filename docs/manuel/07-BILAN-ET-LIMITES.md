# Bilan technique de la réparation 1.25

Symptôme déclaré : l’extension s’ouvre mais ne se connecte pas au moteur. Sans journal du PC utilisateur, la cause exacte de cette installation n’est pas confirmée. L’examen du code a néanmoins permis de corriger plusieurs causes possibles et de rendre le diagnostic observable.

| Problème constaté dans le code | Correction |
|---|---|
| Le lanceur caché ne présentait pas ses erreurs de démarrage. | Message Windows et journal proprement fermé, plus raccourci Diagnostic. |
| Les anciens CMD ne visaient que `.venv` ou exigeaient un marqueur d’essai, malgré l’installation neuve en `.venv-leger`. | Sélection de l’environnement du dossier installé ; aucun marqueur d’essai requis pour démarrer. |
| Le chargement Whisper et des modèles classiques conditionnait l’ouverture du serveur. | Chargement Whisper à la première session audio ; vérification des langues demandées à la session, serveur diagnostic disponible auparavant. |
| Le chemin par défaut pouvait importer l’ancien adaptateur Argos complet. | Adaptateur léger par défaut ; ancien adaptateur uniquement par choix explicite d’environnement. |
| Un fichier `installation-ok.txt` ancien pouvait masquer une installation de modèles incomplète. | Vérification des paires et fichiers Whisper au lieu du seul marqueur. |
| Le popup ne distinguait pas moteur arrêté, ancien moteur ou connexion disponible. | Sonde de santé en lecture seule, bouton et messages précis ; purge des sessions périmées après perte du document hors écran. |
| Les manuels historiques mélangeaient application Tauri, code d’association et moteur actuel. | Manuel actuel unique, carte des fichiers et limites explicites du code historique. |

Le protocole reste v12 ; les anciens moteurs sans sonde sont signalés comme nécessitant une mise à jour. Les modèles et environnements restent conservés lors de la copie. Cette réparation ne fournit pas de modèles africains préconvertis et ne prétend pas résoudre leur besoin mémoire.

Vérifications réalisées et restantes : voir le compte rendu de livraison et les journaux de tests. Les tests automatiques n’évaluent pas la précision sur toutes les langues et ne remplacent pas l’essai de l’installation sur le Windows utilisateur. Un navigateur Chromium local n’était pas disponible et son téléchargement a été refusé par le réseau d’exécution ; aucun test de navigateur installé n’a donc été revendiqué. Le contrôle natif Windows reste nécessaire.
