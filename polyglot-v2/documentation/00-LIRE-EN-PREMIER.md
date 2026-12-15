# Polyglot — documentation de la version 1.25

Ce manuel décrit le moteur Python et l’extension Chrome/Edge réellement livrés. Commencez par l’installation, puis consultez la carte du code avant de modifier un fichier. Le code de l’ancienne application Tauri est conservé dans le dépôt, mais son ancien port 47832 et ses fonctions IA désactivées ne constituent pas le moteur de l’extension actuelle.

| Votre objectif | Document à ouvrir |
|---|---|
| Installer, lancer ou réparer | [Installation et dépannage](01-INSTALLER-ET-DEPANNER.md) |
| Comprendre chaque bouton et ses limites | [Fonctions de l’outil](02-FONCTIONS.md) |
| Trouver le fichier à modifier | [Carte du code et tutoriels](03-MODIFIER-LE-CODE.md) |
| Comprendre le transport des données | [Architecture et protocole](04-ARCHITECTURE-ET-PROTOCOLE.md) |
| Vérifier vos changements avant diffusion | [Tests et distribution](05-TESTER-ET-DISTRIBUER.md) |
| Retrouver une classe ou fonction précise | [Référence générée](06-REFERENCE-CODE.md) |
| Voir ce qui est corrigé et ce qui reste à valider | [Bilan 1.25](07-BILAN-ET-LIMITES.md) |

Les fichiers de `apps/extension/dist` sont compilés : ne les modifiez pas directement. Les fichiers sources sont dans `apps/extension/src`. Les modèles volumineux ne sont pas inclus dans le dépôt ou dans l’archive complète.

La documentation est fournie aussi sous forme d’une page HTML hors ligne : `documentation/OUVRIR_LE_MANUEL.html` dans l’archive installable. Elle ne télécharge rien et ne transmet aucun contenu.
