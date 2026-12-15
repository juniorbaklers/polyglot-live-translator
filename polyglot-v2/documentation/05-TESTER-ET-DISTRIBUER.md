# Vérifier et distribuer vos modifications

## Tests locaux

```sh
pnpm install --frozen-lockfile
pnpm typecheck
pnpm build:extension
node --test apps/extension/tests/*.test.mjs
python -m pip install -r apps/local-engine/tests/requirements.txt
python -m unittest discover -s apps/local-engine/tests
python scripts/build_documentation.py
python scripts/package_extension.py
```

Les tests DOM utilisent jsdom. Les tests audio et traduction emploient des moteurs contrôlés pour vérifier l’ordre, les révisions, l’arrêt, les erreurs et les contrats. Plusieurs tests ouvrent de vrais sockets WebSocket locaux. Cela vérifie le transport et les comportements ; cela ne prouve ni la qualité linguistique d’un modèle ni le fonctionnement de chaque pilote Windows.

`validate_translation.py` interroge un moteur réel déjà lancé avec huit textes de contrôle et crée un rapport à relire. Arrêtez les traductions dans l’extension avant de le lancer. `benchmark.py` compare un vrai extrait audio court à une référence humaine et calcule un taux d’erreur de mots. Les temps de requêtes texte ne mesurent pas le retard de bout en bout sur une vidéo.

## Vérification manuelle sur Windows

1. Installer ou mettre à jour dans un dossier contenant des espaces et, si possible, une apostrophe.
2. Tester Démarrer, Diagnostic, Redémarrer et l’ouverture de session Windows.
3. Dans Chrome puis Edge, vérifier la connexion, un arrêt moteur et un ancien moteur incompatible.
4. Traduire quelques minutes de vidéo en anglais vers français, avec puis sans piste de sous-titres accessible.
5. Arrêter pendant un calcul ; vérifier la dernière phrase, la reprise, le retour du son et les exports.
6. Réduire la fenêtre, relire, corriger, restaurer la dernière session et exporter TXT/SRT.
7. Traduire une page avec liens et formulaires ; restaurer l’original, changer de langue, naviguer et relancer.
8. Tester sans voix installée, sans modèle cible et sans Ollama : l’erreur ou le repli doit être explicite.
9. Sur un PC limité, relever RAM libre et durée des calculs ; ne promettez pas un fonctionnement universel.

## Documentation maintenable

`scripts/build_documentation.py` recrée `docs/manuel/06-REFERENCE-CODE.md` depuis les noms, signatures, docstrings et commentaires présents dans le code. Il produit `artifacts/documentation/OUVRIR_LE_MANUEL.html` et ses copies Markdown. Lancez-le après avoir ajouté ou renommé une fonction. Les explications d’usage dans les autres chapitres sont éditées à la main.

## Archive et GitHub

`scripts/package_extension.py` assemble le moteur, l’extension compilée, les raccourcis et le manuel hors ligne. Il exclut modèles, environnements et secrets. Une archive d’extension seule ne répare pas le moteur Python. Vérifiez la version du manifest et le protocole avant livraison.

Travaillez sur une branche, ouvrez une pull request et relisez les changements. La branche `main` historique n’est pas automatiquement remplacée par un travail sur une branche de version. Distribuez le lien de la bonne branche ou l’archive complète correspondante. Les anciens ZIP version 1.0 du dépôt ne doivent pas être proposés comme version actuelle.

Le workflow GitHub teste le moteur sur Linux et Windows et l’extension sur Linux. Les résultats distants doivent être consultés avant d’annoncer qu’ils passent ; des tests locaux réussis ne prouvent pas qu’un workflow a été exécuté.
