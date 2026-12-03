# Fonctions et réglages disponibles

## Langues et entrée

L’audio est reconnu en anglais, français, espagnol et chinois mandarin. Les textes peuvent être traduits entre anglais, français, espagnol et chinois simplifié avec les modèles installés, éventuellement en passant par une langue pivot. Automatique utilise la détection audio ; pour les pages web, il utilise la langue déclarée dans le document et demande une sélection manuelle si nécessaire.

Dioula (`dyu`), baoulé (`bci`) et wolof (`wol`) sont expérimentaux. Leurs modèles sont facultatifs. Leur reconnaissance audio directe n’est pas prise en charge : en langue source, ils nécessitent une piste de sous-titres accessible ou du texte de page. La conversion de ces modèles conserve son contrôle de 5 Go de RAM disponible et ses besoins de disque ; cette version ne fournit pas de modèles déjà convertis.

**Texte à traduire** : Automatique privilégie les sous-titres accessibles du lecteur, sinon le son de l’onglet. Vous pouvez imposer le son ou les sous-titres. Le microphone du PC n’est pas requis pour capturer le son d’un onglet.

## Lecture vidéo

- **Démarrer / Arrêter** : ouvre une session locale ou arrête la collecte en finalisant le texte déjà reçu. L’arrêt peut prendre du temps si le moteur calcule encore.
- **Afficher la fenêtre** : réaffiche les sous-titres masqués sans créer une deuxième capture.
- **Affichage et voix** : fenêtre seule, fenêtre avec voix traduite, ou voix seule. La voix lit les phrases finales ; elle n’est pas un doublage synchronisé.
- **Couper la voix originale** : coupe la restitution pendant la traduction vocale en gardant le flux source capturé ; le réglage initial est rétabli à l’arrêt.
- **Lecture finale / progressive** : finale privilégie des passages stables ; progressive affiche aussi des brouillons révisables. Un passage final peut encore contenir une erreur de reconnaissance ou de traduction.
- **Les deux / traduction** : affiche le texte source avec sa traduction ou la traduction seule.
- **Déplacer / redimensionner** : poignée et coin de redimensionnement, avec taille mémorisée et bornée par l’écran. La molette permet de relire les lignes précédentes.
- **Revenir au direct / pages de l’historique** : conserve votre relecture sans imposer le saut vers le dernier texte.

Un fichier audio indépendant est créé toutes les trois secondes. La reconnaissance réévalue une fenêtre bornée à douze secondes. Une pause, une phrase stable ou une frontière courte prudente déclenche la finalisation. Le délai réel dépend du matériel, des modèles et de la parole. En surcharge, le moteur interrompt la collecte et essaie de terminer les passages reçus ; il ne garantit pas de suivre tous les débits de parole.

## Texte complet, export et étude

Le document complet rassemble les phrases finalisées et permet une relecture avec retouches. L’export TXT fournit le texte ; l’export SRT utilise les repères temporels disponibles. Le résumé et le quiz sont extractifs et locaux : ils utilisent le texte présent, sans vérifier scientifiquement ses affirmations. Ils doivent être recalculés après retouche.

Les dernières phrases finales sont sauvegardées pendant la session dans ce navigateur. **Dernière session** restaure cette sauvegarde lorsque la traduction est arrêtée. Il s’agit d’une seule dernière session, pas d’un historique durable de tous vos cours. Exportez les documents importants.

Une correction personnelle mémorisée s’applique à la même phrase normalisée et à la même paire de langues. Elle ne réentraîne pas un modèle. Le moteur accepte au maximum 100 corrections et 500 termes de glossaire.

## Domaines, glossaire et experts

Le sujet ajoute du vocabulaire de reconnaissance : IA générative, machine learning, deep learning, développement, DevOps, SIG/FME, commerce, sondages, santé, droit, éducation, sciences, mathématiques, finance, tourisme, musique, religion, sport, ingénierie, agriculture et actualités.

Le glossaire indique `source`, `target`, `term`, `translation` et un `domain` facultatif. Import/export JSON version 1. Des codes futurs peuvent être préparés, mais leur présence dans le glossaire n’installe aucun modèle. Les termes intégrés couvrent les directions entre anglais, français, espagnol et chinois ; vos ajouts prennent leur place dans la même limite de 500 entrées.

Le moteur **Classique local** fonctionne sans Ollama. **Expert IA** utilise un Ollama déjà installé sur localhost, avec un modèle local et un expert général, technique, pédagogique, oral ou personnalisé. Aucun modèle Ollama n’est téléchargé automatiquement. Une réponse invalide, des termes altérés ou certains écarts de nombres/négations provoquent un repli classique. Ces contrôles restent heuristiques, pas une validation complète de sens.

La précision audio renforcée augmente le travail de reconnaissance. Le choix tiny/base/small dépend de la RAM disponible et des modèles présents. Une machine faible ne devient pas plus rapide en sélectionnant un modèle plus lourd.

## Voix

La voix système utilise les voix locales autorisées du navigateur. Piper est facultatif et nécessite une voix installée pour la langue cible. Le choix Automatique essaie Piper puis la voix système. Une voix absente n’est pas créée artificiellement ; le texte reste lisible. La vitesse de lecture se règle séparément de celle de la vidéo.

## Pages web

**Traduire la page web** remplace les nœuds textuels du document principal. **Voir la page originale** arrête la traduction et restaure seulement les textes que le site n’a pas modifiés depuis. Les liens, leurs événements, les champs et le code sont conservés. La traduction est faite comme texte, sans injection HTML.

Un lancement traite au plus 500 nœuds de 4000 caractères ; relancez pour les textes ajoutés ou la suite. Les phrases coupées entre plusieurs balises sont traduites par fragments, ce qui peut réduire leur naturel. PDF, images, canvas, iframes, shadow DOM et pages internes du navigateur sont exclus.

## Coût et confidentialité

Aucune API payante n’est appelée par le moteur Python actuel. Installation et téléchargements facultatifs utilisent Internet ; l’usage local bloque les connexions Python hors localhost. La vidéo du site peut toujours nécessiter Internet. La RAM et le disque sont des contraintes matérielles, pas des fonctions payantes. Les licences des modèles africains doivent être examinées avant un usage commercial ; leur caractère expérimental reste affiché.
