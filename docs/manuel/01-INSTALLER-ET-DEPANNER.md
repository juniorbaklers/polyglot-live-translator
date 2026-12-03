# Installer, démarrer et réparer

## Mise à jour d’un outil déjà installé

1. Décompressez la totalité de `Polyglot_Complet_1_25.zip` dans un dossier temporaire.
2. Arrêtez la traduction et exportez les textes que vous souhaitez conserver.
3. Ouvrez `INSTALLER_POLYGLOT.vbs`. Choisissez le dossier installé qui contient `moteur-local` et `extension`, par exemple `Polyglot_Sans_Code_V14`. Choisir directement `moteur-local` est également accepté.
4. Utilisez « Arrêter le moteur du dossier choisi », puis « Installer / mettre à jour ».
5. Dans `chrome://extensions` ou `edge://extensions`, rechargez Polyglot si le même dossier est déjà chargé. Pour une première installation, activez Mode développeur, puis Charger l’extension non empaquetée et sélectionnez le dossier `extension` installé.
6. Actualisez les pages ouvertes avant la mise à jour.

Le programme garde les environnements Python, les modèles et votre `VOCABULAIRE.txt`. Il vérifie réellement les fichiers de modèles ; un ancien fichier `installation-ok.txt` ne suffit plus à considérer l’installation comme complète. Une réparation de modèles manquants nécessite Internet. Une mise à jour fonctionnelle ne doit pas être confondue avec une installation neuve.

## Installation neuve

L’installateur demande Python 3.11 64 bits avec son lanceur `py`. Le moteur léger est créé dans `.venv-leger`. Les modèles de transcription et de traduction sont téléchargés au premier usage de l’installateur. La consommation réseau et disque dépend des modèles effectivement installés ; ce manuel ne garantit pas une taille unique.

## Les trois raccourcis du dossier installé

| Fichier | Action |
|---|---|
| `DEMARRER_POLYGLOT.vbs` | Démarre le moteur en arrière-plan s’il ne répond pas déjà. Aucune fenêtre principale n’est nécessaire. |
| `REDEMARRER_POLYGLOT.vbs` | Après votre confirmation, arrête uniquement le moteur de ce dossier puis le relance. Arrêtez d’abord la traduction. |
| `DIAGNOSTIC_POLYGLOT.vbs` | Vérifie la connexion, l’environnement Python et les fichiers audio ; crée `moteur-local/diagnostic-polyglot.json`. |
| `INSTALLER_POLYGLOT.vbs` | Ouvre l’interface d’installation avec Démarrer, Redémarrer et Diagnostic. |

`DEMARRER_POLYGLOT.lnk` reste également disponible lorsqu’un raccourci Windows a été créé. Les fichiers `DEMARRER.cmd`, `DEMARRER_LEGER.cmd` et `DEMARRER_PRECISION.cmd` sont des secours visibles ; ils savent désormais retrouver l’environnement installé sans exiger le marqueur de l’ancien essai léger.

Le démarrage automatique utilise le raccourci du compte utilisateur dans le dossier Démarrage de Windows. Ne déplacez pas le dossier après activation ; sinon réinstallez les raccourcis depuis son nouvel emplacement.

## L’extension ne se connecte pas

Cliquez sur **Vérifier la connexion au moteur** dans Polyglot. La sonde ne capture aucun audio et ne prend pas la session de traduction.

| Résultat | Que faire |
|---|---|
| Moteur arrêté ou démarrage échoué | Lancez `DEMARRER_POLYGLOT.vbs`, puis vérifiez à nouveau. Si l’échec persiste, ouvrez Diagnostic. |
| Moteur ancien ou incompatible | Mettez à jour moteur ET extension, rechargez l’extension et redémarrez le moteur. |
| Moteur connecté, traduction déjà active | Arrêtez la traduction de l’autre page ou vidéo. Une seule session utilise le moteur. |
| Bibliothèque ou environnement absent | Utilisez Installer / mettre à jour dans le bon dossier. Ne supprimez pas les modèles. |
| Modèle de langue absent | Installez la paire nécessaire. Les modèles africains sont des ajouts distincts. |
| Chargement du modèle audio | Patientez au premier lancement audio. Les pages et sous-titres accessibles n’ont pas besoin de charger Whisper. |
| Accès refusé à une page | Vérifiez l’accès de l’extension au site ; les pages internes et certains documents protégés sont exclus. |

Le rapport diagnostic contient des états techniques, la présence de modules et modèles, mais ne copie pas la transcription, l’audio ou le journal complet. Il indique la présence des modules, pas une garantie que chaque DLL native fonctionnera sur votre Windows. Le journal local `moteur-auto.log` contient les détails d’un échec d’importation ou de chargement ; vous pouvez le lire avec le Bloc-notes.

Si un programme occupe le port 47833 depuis un autre dossier, le redémarrage du dossier choisi ne le termine pas. Retrouvez le dossier réellement utilisé ; ne fermez pas tous les processus Python de l’ordinateur.
